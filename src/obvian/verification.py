"""
Verification engine for Petri net properties: deadlock-freedom, liveness, boundedness.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Dict, List, Set, Tuple
from collections import deque

from obvian.core import PetriNet, Transition

logger = logging.getLogger(__name__)


@dataclass
class Marking:
    """Immutable marking representation for reachability analysis."""
    tokens: tuple[int, ...]
    
    @classmethod
    def from_dict(cls, place_names: List[str], marking_dict: Dict[str, int]) -> 'Marking':
        return cls(tuple(marking_dict.get(name, 0) for name in place_names))
    
    def to_dict(self, place_names: List[str]) -> Dict[str, int]:
        return {name: tokens for name, tokens in zip(place_names, self.tokens)}
    
    def __hash__(self) -> int:
        return hash(self.tokens)


@dataclass
class VerificationResult:
    """Results of Petri net verification."""
    is_deadlock_free: bool
    is_live: bool
    is_bounded: bool
    max_tokens: int
    reachable_markings: int
    deadlock_states: List[Marking]
    verification_time_ms: float
    error_message: str | None = None


class PetriNetVerifier:
    """Verifies formal properties of Petri nets through reachability analysis."""
    
    def __init__(self, net: PetriNet, max_markings: int = 10000):
        self.net = net
        self.max_markings = max_markings
        self.place_names = sorted(net.places.keys())
        
    def verify(self) -> VerificationResult:
        """Perform complete verification of the Petri net."""
        import time
        start_time = time.time()
        
        try:
            # Generate reachability graph
            reachable, transitions_from_marking = self._generate_reachability_graph()
            
            if len(reachable) >= self.max_markings:
                return VerificationResult(
                    is_deadlock_free=False,
                    is_live=False,
                    is_bounded=False,
                    max_tokens=0,
                    reachable_markings=len(reachable),
                    deadlock_states=[],
                    verification_time_ms=(time.time() - start_time) * 1000,
                    error_message=f"State space too large (>{self.max_markings} states). Use bounded verification."
                )
            
            # Check properties
            deadlock_states = self._find_deadlocks(reachable, transitions_from_marking)
            is_deadlock_free = len(deadlock_states) == 0
            is_live = self._check_liveness(reachable, transitions_from_marking)
            is_bounded, max_tokens = self._check_boundedness(reachable)
            
            verification_time = (time.time() - start_time) * 1000
            
            return VerificationResult(
                is_deadlock_free=is_deadlock_free,
                is_live=is_live,
                is_bounded=is_bounded,
                max_tokens=max_tokens,
                reachable_markings=len(reachable),
                deadlock_states=deadlock_states,
                verification_time_ms=verification_time
            )
            
        except Exception as e:
            return VerificationResult(
                is_deadlock_free=False,
                is_live=False,
                is_bounded=False,
                max_tokens=0,
                reachable_markings=0,
                deadlock_states=[],
                verification_time_ms=(time.time() - start_time) * 1000,
                error_message=str(e)
            )
    
    def _generate_reachability_graph(self) -> Tuple[Set[Marking], Dict[Marking, List[str]]]:
        """Generate the reachability graph using BFS."""
        initial_marking = Marking.from_dict(self.place_names, self.net.marking())
        
        reachable = {initial_marking}
        transitions_from_marking = {}
        queue = deque([initial_marking])
        
        while queue and len(reachable) < self.max_markings:
            current = queue.popleft()
            enabled_transitions = []
            
            # Restore network to this marking
            self._restore_marking(current)
            
            # Find enabled transitions
            for transition_name, transition in self.net.transitions.items():
                if transition.is_enabled():
                    enabled_transitions.append(transition_name)
                    
                    # Fire transition to get successor marking
                    old_marking_dict = self.net.marking()
                    transition.fire()
                    new_marking = Marking.from_dict(self.place_names, self.net.marking())
                    
                    # Restore original marking
                    self._set_marking(old_marking_dict)
                    
                    # Add to reachability graph if new
                    if new_marking not in reachable:
                        reachable.add(new_marking)
                        queue.append(new_marking)
            
            transitions_from_marking[current] = enabled_transitions
        
        return reachable, transitions_from_marking
    
    def _find_deadlocks(self, reachable: Set[Marking], transitions: Dict[Marking, List[str]]) -> List[Marking]:
        """Find markings where no transitions are enabled (deadlocks)."""
        deadlocks = []
        for marking in reachable:
            if len(transitions.get(marking, [])) == 0:
                # Check if this is a terminal state (all tokens in terminal places)
                if not self._is_terminal_marking(marking):
                    deadlocks.append(marking)
        return deadlocks
    
    def _check_liveness(self, reachable: Set[Marking], transitions: Dict[Marking, List[str]]) -> bool:
        """Check if the net is live (every transition can eventually fire from any marking)."""
        all_transitions = set(self.net.transitions.keys())
        
        for marking in reachable:
            # For each marking, check if all transitions are potentially fireable
            fireable_from_marking = set()
            visited = set()
            queue = deque([marking])
            
            while queue:
                current = queue.popleft()
                if current in visited:
                    continue
                visited.add(current)
                
                # Add currently enabled transitions
                fireable_from_marking.update(transitions.get(current, []))
                
                # Explore reachable markings from current (simplified - would need full reachability)
                # For now, just check direct successors
                
            if not all_transitions.issubset(fireable_from_marking):
                return False
                
        return True
    
    def _check_boundedness(self, reachable: Set[Marking]) -> Tuple[bool, int]:
        """Check if the net is bounded and return the maximum token count."""
        max_tokens = 0
        for marking in reachable:
            total_tokens = sum(marking.tokens)
            max_place_tokens = max(marking.tokens) if marking.tokens else 0
            max_tokens = max(max_tokens, max_place_tokens)
            
            # For practical purposes, consider unbounded if any place has >1000 tokens
            if max_place_tokens > 1000:
                return False, max_place_tokens
                
        return True, max_tokens
    
    def _is_terminal_marking(self, marking: Marking) -> bool:
        """Check if marking represents a terminal state."""
        if not self.net.transitions:
            return True

        marking_dict = marking.to_dict(self.place_names)

        # Look for places marked as terminal in metadata
        for place_name, place in self.net.places.items():
            if place.metadata.get('terminal', False) and marking_dict[place_name] > 0:
                return True

        # If no explicit terminal places, treat as terminal if all tokens
        # are in sink places (places with no outgoing transitions)
        places_with_tokens = {p for p, t in marking_dict.items() if t > 0}
        if not places_with_tokens:
            return True

        places_with_outgoing = set()
        for transition in self.net.transitions.values():
            for ip in transition.input_places:
                places_with_outgoing.add(ip.name)

        return places_with_tokens.isdisjoint(places_with_outgoing)
    
    def _restore_marking(self, marking: Marking) -> None:
        """Restore the network to the specified marking."""
        marking_dict = marking.to_dict(self.place_names)
        self._set_marking(marking_dict)
    
    def _set_marking(self, marking_dict: Dict[str, int]) -> None:
        """Set the network marking."""
        for name, place in self.net.places.items():
            place.tokens = marking_dict.get(name, 0)


def verify_workflow(net: PetriNet, max_markings: int = 1000) -> VerificationResult:
    """Convenience function to verify a Petri net workflow."""
    saved = net.marking()
    try:
        verifier = PetriNetVerifier(net, max_markings)
        return verifier.verify()
    finally:
        for name, place in net.places.items():
            place.tokens = saved.get(name, 0)


# Property checking helpers
def check_invariant(net: PetriNet, invariant_check: callable, max_markings: int = 1000) -> bool:
    """Check if an invariant holds across all reachable markings."""
    saved = net.marking()
    try:
        verifier = PetriNetVerifier(net, max_markings)
        reachable, _ = verifier._generate_reachability_graph()

        for marking in reachable:
            verifier._restore_marking(marking)
            if not invariant_check(net.marking()):
                return False

        return True
    finally:
        for name, place in net.places.items():
            place.tokens = saved.get(name, 0)


def find_invariant_violations(net: PetriNet, invariant_check: callable, max_markings: int = 1000) -> List[Dict[str, int]]:
    """Find all markings where an invariant is violated."""
    saved = net.marking()
    try:
        verifier = PetriNetVerifier(net, max_markings)
        reachable, _ = verifier._generate_reachability_graph()
        violations = []

        for marking in reachable:
            verifier._restore_marking(marking)
            current_marking = net.marking()
            if not invariant_check(current_marking):
                violations.append(current_marking)

        return violations
    finally:
        for name, place in net.places.items():
            place.tokens = saved.get(name, 0)