"""Tests for Petri net verification functionality."""

import pytest
from obvian.core import PetriNet
from obvian.verification import PetriNetVerifier, verify_workflow, check_invariant, VerificationResult


class TestPetriNetVerifier:
    def test_simple_linear_workflow_is_live_and_deadlock_free(self):
        """Test that a simple linear workflow passes all checks."""
        net = PetriNet("simple")
        net.add_place("start", tokens=1)
        net.add_place("middle")
        net.add_place("end")
        net.add_transition("t1", inputs=["start"], outputs=["middle"])
        net.add_transition("t2", inputs=["middle"], outputs=["end"])
        
        result = verify_workflow(net)
        
        assert result.is_deadlock_free
        assert result.is_bounded
        assert result.max_tokens <= 1
        assert result.reachable_markings >= 3  # start, middle, end markings
        assert result.error_message is None
    
    def test_deadlocking_workflow_detected(self):
        """Test that deadlocks are properly detected."""
        net = PetriNet("deadlock_test")
        
        # Create a classic dining philosophers deadlock scenario
        net.add_place("philosopher_1", tokens=1)
        net.add_place("philosopher_2", tokens=1)
        net.add_place("fork_1", tokens=1)
        net.add_place("fork_2", tokens=1)
        
        # Each philosopher tries to get both forks
        net.add_transition("p1_get_f1", inputs=["philosopher_1", "fork_1"], outputs=["p1_has_f1"])
        net.add_place("p1_has_f1")
        net.add_transition("p1_get_f2", inputs=["p1_has_f1", "fork_2"], outputs=["p1_eating"])
        net.add_place("p1_eating")
        
        net.add_transition("p2_get_f2", inputs=["philosopher_2", "fork_2"], outputs=["p2_has_f2"])
        net.add_place("p2_has_f2")
        net.add_transition("p2_get_f1", inputs=["p2_has_f2", "fork_1"], outputs=["p2_eating"])
        net.add_place("p2_eating")
        
        result = verify_workflow(net)
        
        # Should detect deadlock
        assert not result.is_deadlock_free
        assert len(result.deadlock_states) > 0
    
    def test_bounded_workflow(self):
        """Test boundedness checking."""
        net = PetriNet("bounded_test")
        net.add_place("producer", tokens=1)
        net.add_place("buffer")
        net.add_place("consumer", tokens=1)
        
        # Producer generates items
        net.add_transition("produce", inputs=["producer"], outputs=["producer", "buffer"])
        # Consumer consumes items
        net.add_transition("consume", inputs=["buffer", "consumer"], outputs=["consumer"])
        
        result = verify_workflow(net, max_markings=50)
        
        # Should be unbounded (buffer can grow indefinitely)
        assert not result.is_bounded or result.max_tokens > 10
    
    def test_custom_invariant_checking(self):
        """Test custom invariant verification."""
        net = PetriNet("invariant_test")
        net.add_place("tokens_a", tokens=3)
        net.add_place("tokens_b", tokens=2)
        net.add_transition("move", inputs=["tokens_a"], outputs=["tokens_b"])
        
        # Invariant: total tokens should always be 5
        def total_tokens_invariant(marking):
            return marking.get("tokens_a", 0) + marking.get("tokens_b", 0) == 5
        
        assert check_invariant(net, total_tokens_invariant)
        
        # Invariant that should fail: tokens_a never exceeds 2
        def max_tokens_a(marking):
            return marking.get("tokens_a", 0) <= 2
        
        assert not check_invariant(net, max_tokens_a)  # Should fail because we start with 3
    
    def test_verification_timeout(self):
        """Test that verification handles large state spaces gracefully."""
        # Create a net with potentially large state space
        net = PetriNet("large_state")
        net.add_place("counter", tokens=10)
        net.add_place("workspace")
        
        # Transition that could create many states
        net.add_transition("split", inputs=["counter"], outputs=["workspace", "workspace"])
        
        # Verify with low max_markings to trigger timeout
        result = verify_workflow(net, max_markings=5)
        
        # Should either complete or return error about state space size
        assert isinstance(result, VerificationResult)
        if result.error_message:
            assert "too large" in result.error_message.lower()
    
    def test_empty_net_verification(self):
        """Test verification of empty net."""
        net = PetriNet("empty")
        result = verify_workflow(net)
        
        assert result.is_deadlock_free  # Vacuously true
        assert result.is_bounded
        assert result.reachable_markings == 1  # Just the initial empty marking
    
    def test_terminal_place_recognition(self):
        """Test that terminal places are properly recognized."""
        net = PetriNet("terminal_test")
        net.add_place("start", tokens=1)
        net.add_place("end")
        net.add_transition("finish", inputs=["start"], outputs=["end"])
        
        # Mark end as terminal
        net.places["end"].metadata["terminal"] = True
        
        result = verify_workflow(net)
        
        # Should be deadlock-free because end state is terminal
        assert result.is_deadlock_free


class TestVerificationMetrics:
    def test_verification_timing(self):
        """Test that verification reports timing information."""
        net = PetriNet("timing_test")
        net.add_place("start", tokens=1)
        net.add_place("end")
        net.add_transition("work", inputs=["start"], outputs=["end"])
        
        result = verify_workflow(net)
        
        assert result.verification_time_ms >= 0
        assert isinstance(result.verification_time_ms, (int, float))
    
    def test_reachable_markings_count(self):
        """Test that reachable markings are counted correctly."""
        net = PetriNet("counting_test")
        net.add_place("p1", tokens=1)
        net.add_place("p2")
        net.add_place("p3")
        
        net.add_transition("t1", inputs=["p1"], outputs=["p2"])
        net.add_transition("t2", inputs=["p2"], outputs=["p3"])
        net.add_transition("t3", inputs=["p3"], outputs=["p1"])  # Cycle back
        
        result = verify_workflow(net)
        
        # Should find exactly 3 reachable markings (one for each place having the token)
        assert result.reachable_markings == 3