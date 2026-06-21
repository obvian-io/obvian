"""Tests for human-in-the-loop workflow functionality."""

import pytest
import asyncio
import time
from obvian.human import (
    HumanPlace, HumanTransition, HumanGateway, HumanTask, HumanTaskStatus,
    LogNotificationChannel, create_human_approval_workflow
)
from obvian.core import PetriNet


class TestHumanPlace:
    def test_human_place_creation(self):
        """Test creating a human place with proper metadata."""
        place = HumanPlace(
            name="approval_needed",
            prompt="Please approve this request",
            options=["approve", "reject"],
            timeout_seconds=3600,
            assigned_to="manager"
        )
        
        assert place.name == "approval_needed"
        assert place.prompt == "Please approve this request"
        assert place.options == ["approve", "reject"]
        assert place.timeout_seconds == 3600
        assert place.assigned_to == "manager"
        assert place.metadata["type"] == "human"
    
    def test_human_place_defaults(self):
        """Test human place with default values."""
        place = HumanPlace(
            name="simple_approval",
            prompt="Approve?",
            options=["yes", "no"]
        )
        
        assert place.timeout_seconds == 3600  # Default 1 hour
        assert place.assigned_to is None
        assert place.escalation_action is None


class TestHumanTransition:
    def test_human_transition_creation(self):
        """Test creating human response transitions."""
        approval_place = HumanPlace("pending", "Approve?", ["approve", "reject"])
        
        transition = HumanTransition(
            name="approve_action",
            human_place=approval_place,
            response_value="approve"
        )
        
        assert transition.name == "approve_action"
        assert transition.human_place == approval_place
        assert transition.response_value == "approve"
    
    def test_human_transition_enabling(self):
        """Test that human transitions are enabled based on responses."""
        # Reset gateway for clean test
        HumanGateway.reset()
        gateway = HumanGateway.instance()
        
        approval_place = HumanPlace("pending", "Approve?", ["approve", "reject"])
        approval_place.tokens = 1  # Has tokens
        
        approve_transition = HumanTransition(
            name="approve",
            human_place=approval_place,
            response_value="approve"
        )
        
        # Should not be enabled without human response
        assert not approve_transition.is_enabled()
        
        # Create and complete a human task
        task = HumanTask(
            id="test_task_123",
            prompt=approval_place.prompt,
            options=approval_place.options,
            context={},
            timeout_seconds=approval_place.timeout_seconds,
            escalation_action=approval_place.escalation_action,
            assigned_to=approval_place.assigned_to
        )
        
        task.status = HumanTaskStatus.NOTIFIED
        gateway.tasks[task.id] = task
        gateway.place_to_task[approval_place.name] = task.id

        # Complete task with approve response
        gateway.respond(task.id, "approve", "test_user")
        
        # Now transition should be enabled
        assert approve_transition.is_enabled()


class TestHumanGateway:
    def setup_method(self):
        """Reset gateway before each test."""
        HumanGateway.reset()
        self.gateway = HumanGateway.instance()
    
    def test_singleton_pattern(self):
        """Test that HumanGateway uses singleton pattern."""
        gateway1 = HumanGateway.instance()
        gateway2 = HumanGateway.instance()
        
        assert gateway1 is gateway2
    
    @pytest.mark.asyncio
    async def test_create_human_task(self):
        """Test creating and notifying human tasks."""
        place = HumanPlace("test_place", "Test prompt", ["option1", "option2"])
        
        # Add a log notification channel for testing
        self.gateway.add_notification_channel(LogNotificationChannel())
        
        task = await self.gateway.create_human_task(place, {"key": "value"})
        
        assert task.prompt == "Test prompt"
        assert task.options == ["option1", "option2"]
        assert task.context == {"key": "value"}
        assert task.status == HumanTaskStatus.NOTIFIED
        assert task.id in self.gateway.tasks
    
    def test_respond_to_task(self):
        """Test responding to human tasks."""
        task = HumanTask(
            id="test_123",
            prompt="Choose",
            options=["A", "B"],
            context={},
            timeout_seconds=3600,
            escalation_action=None,
            assigned_to=None
        )
        task.status = HumanTaskStatus.NOTIFIED
        
        self.gateway.tasks[task.id] = task
        
        # Valid response
        success = self.gateway.respond("test_123", "A", "user123")
        
        assert success
        assert task.status == HumanTaskStatus.COMPLETED
        assert task.response.response == "A"
        assert task.response.user_id == "user123"
    
    def test_invalid_response(self):
        """Test handling invalid responses."""
        task = HumanTask(
            id="test_456",
            prompt="Choose",
            options=["X", "Y"],
            context={},
            timeout_seconds=3600,
            escalation_action=None,
            assigned_to=None
        )
        task.status = HumanTaskStatus.NOTIFIED
        
        self.gateway.tasks[task.id] = task
        
        # Invalid response
        success = self.gateway.respond("test_456", "Z", "user123")
        
        assert not success
        assert task.status == HumanTaskStatus.NOTIFIED  # Unchanged
    
    def test_timeout_checking(self):
        """Test timeout detection for human tasks."""
        # Create task with very short timeout
        task = HumanTask(
            id="timeout_test",
            prompt="Quick response needed",
            options=["fast", "slow"],
            context={},
            timeout_seconds=0.1,  # Very short timeout
            escalation_action=None,
            assigned_to=None
        )
        task.status = HumanTaskStatus.NOTIFIED
        task.created_at = time.time() - 1  # Created 1 second ago
        
        self.gateway.tasks[task.id] = task
        
        expired = self.gateway.check_timeouts()
        
        assert len(expired) == 1
        assert expired[0].id == "timeout_test"
        assert expired[0].status == HumanTaskStatus.TIMEOUT
    
    def test_get_pending_tasks(self):
        """Test retrieving pending tasks."""
        # Add pending task
        pending_task = HumanTask(
            id="pending_123",
            prompt="Waiting",
            options=["ok"],
            context={},
            timeout_seconds=3600,
            escalation_action=None,
            assigned_to=None
        )
        pending_task.status = HumanTaskStatus.NOTIFIED
        
        # Add completed task
        completed_task = HumanTask(
            id="completed_456",
            prompt="Done", 
            options=["ok"],
            context={},
            timeout_seconds=3600,
            escalation_action=None,
            assigned_to=None
        )
        completed_task.status = HumanTaskStatus.COMPLETED
        
        self.gateway.tasks[pending_task.id] = pending_task
        self.gateway.tasks[completed_task.id] = completed_task
        
        pending = self.gateway.get_pending_tasks()
        
        assert len(pending) == 1
        assert pending[0].id == "pending_123"


class TestLogNotificationChannel:
    @pytest.mark.asyncio
    async def test_log_notification(self):
        """Test that log notifications are sent successfully."""
        channel = LogNotificationChannel()
        
        task = HumanTask(
            id="log_test",
            prompt="Test notification",
            options=["option1", "option2"],
            context={"test": "data"},
            timeout_seconds=3600,
            escalation_action=None,
            assigned_to="test_user"
        )
        
        # Should not raise exception and should return True
        success = await channel.send_notification(task)
        assert success


class TestHumanWorkflowIntegration:
    def test_approval_workflow_creation(self):
        """Test creating a complete human approval workflow."""
        net = create_human_approval_workflow()
        
        assert "request_submitted" in net.places
        assert "pending_approval" in net.places
        assert "approved" in net.places
        assert "rejected" in net.places
        
        # Check that pending_approval is a HumanPlace
        approval_place = net.places["pending_approval"]
        assert isinstance(approval_place, HumanPlace)
        assert approval_place.options == ["approve", "reject"]
        
        # Check transitions exist
        assert "submit_for_approval" in net.transitions
        assert "approve_request" in net.transitions
        assert "reject_request" in net.transitions
        
        # Check human transitions
        approve_trans = net.transitions["approve_request"]
        reject_trans = net.transitions["reject_request"]
        
        assert isinstance(approve_trans, HumanTransition)
        assert isinstance(reject_trans, HumanTransition)
        assert approve_trans.response_value == "approve"
        assert reject_trans.response_value == "reject"