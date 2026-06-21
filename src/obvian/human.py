"""
Human-in-the-loop workflow components.
Handles human decision points, notifications, and response processing.
"""

from __future__ import annotations

import asyncio
import logging
import time
import uuid
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Callable
import threading

from obvian.core import Place, Transition

logger = logging.getLogger(__name__)


class HumanTaskStatus(Enum):
    PENDING = "pending"
    NOTIFIED = "notified"
    COMPLETED = "completed"
    TIMEOUT = "timeout"
    ESCALATED = "escalated"


@dataclass
class HumanResponse:
    """Response from a human to a task."""
    task_id: str
    user_id: str
    response: str
    data: Dict[str, Any] = field(default_factory=dict)
    timestamp: float = field(default_factory=time.time)


@dataclass
class HumanTask:
    """A task requiring human input."""
    id: str
    prompt: str
    options: List[str]
    context: Dict[str, Any]
    timeout_seconds: int
    escalation_action: str | None
    assigned_to: str | None
    status: HumanTaskStatus = HumanTaskStatus.PENDING
    created_at: float = field(default_factory=time.time)
    notified_at: Optional[float] = None
    completed_at: Optional[float] = None
    response: Optional[HumanResponse] = None
    
    @property
    def is_expired(self) -> bool:
        if self.timeout_seconds <= 0:
            return False
        return (time.time() - self.created_at) > self.timeout_seconds


class HumanPlace(Place):
    """A special place that requires human input to proceed."""
    
    def __init__(
        self,
        name: str,
        prompt: str,
        options: List[str],
        timeout_seconds: int = 3600,
        escalation_action: str | None = None,
        assigned_to: str | None = None,
        **kwargs
    ):
        super().__init__(name, **kwargs)
        self.prompt = prompt
        self.options = options
        self.timeout_seconds = timeout_seconds
        self.escalation_action = escalation_action
        self.assigned_to = assigned_to
        self.metadata.update({
            'type': 'human',
            'prompt': prompt,
            'options': options,
            'timeout': timeout_seconds,
            'escalation': escalation_action,
            'assigned_to': assigned_to
        })


class HumanTransition(Transition):
    """A transition that fires based on human response."""
    
    def __init__(
        self,
        name: str,
        human_place: HumanPlace,
        response_value: str,
        **kwargs
    ):
        super().__init__(name, **kwargs)
        self.human_place = human_place
        self.response_value = response_value
        
    def is_enabled(self) -> bool:
        # Check if human place has tokens and matching response
        if self.human_place.tokens <= 0:
            return False
            
        # Check if there's a completed human task with matching response
        gateway = HumanGateway.instance()
        if gateway:
            task = gateway.get_task_for_place(self.human_place.name)
            if task and task.status == HumanTaskStatus.COMPLETED:
                return task.response and task.response.response == self.response_value
        
        return False


class NotificationChannel:
    """Base class for human notification channels."""
    
    async def send_notification(self, task: HumanTask) -> bool:
        """Send notification for a human task. Returns True if successful."""
        raise NotImplementedError


class WebhookNotificationChannel(NotificationChannel):
    """Sends notifications via HTTP webhook."""
    
    def __init__(self, webhook_url: str, headers: Dict[str, str] = None):
        self.webhook_url = webhook_url
        self.headers = headers or {}
    
    async def send_notification(self, task: HumanTask) -> bool:
        try:
            import aiohttp
            payload = {
                'task_id': task.id,
                'prompt': task.prompt,
                'options': task.options,
                'context': task.context,
                'assigned_to': task.assigned_to,
                'timeout_seconds': task.timeout_seconds
            }
            
            async with aiohttp.ClientSession() as session:
                async with session.post(
                    self.webhook_url,
                    json=payload,
                    headers=self.headers
                ) as response:
                    return response.status == 200
        except Exception as e:
            logger.error(f"Failed to send webhook notification: {e}")
            return False


class LogNotificationChannel(NotificationChannel):
    """Simple logging-based notification for testing."""
    
    async def send_notification(self, task: HumanTask) -> bool:
        logger.info(f"🚨 HUMAN INPUT REQUIRED 🚨")
        logger.info(f"Task ID: {task.id}")
        logger.info(f"Prompt: {task.prompt}")
        logger.info(f"Options: {', '.join(task.options)}")
        if task.context:
            logger.info(f"Context: {task.context}")
        if task.assigned_to:
            logger.info(f"Assigned to: {task.assigned_to}")
        logger.info(f"Timeout: {task.timeout_seconds}s")
        logger.info(f"To respond: HumanGateway.respond('{task.id}', 'your_choice')")
        return True


class HumanGateway:
    """Manages human tasks, notifications, and responses."""
    
    _instance: Optional['HumanGateway'] = None
    _lock = threading.Lock()
    
    def __init__(self):
        self.tasks: Dict[str, HumanTask] = {}
        self.place_to_task: Dict[str, str] = {}  # place_name -> task_id
        self.notification_channels: List[NotificationChannel] = []
        self.response_handlers: List[Callable[[HumanResponse], None]] = []
        
    @classmethod
    def instance(cls) -> 'HumanGateway':
        """Get the singleton instance."""
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = cls()
        return cls._instance
    
    @classmethod
    def reset(cls) -> None:
        """Reset the singleton (useful for testing)."""
        cls._instance = None
    
    def add_notification_channel(self, channel: NotificationChannel) -> None:
        self.notification_channels.append(channel)
    
    def add_response_handler(self, handler: Callable[[HumanResponse], None]) -> None:
        self.response_handlers.append(handler)
    
    async def create_human_task(
        self,
        place: HumanPlace,
        context: Dict[str, Any] = None
    ) -> HumanTask:
        """Create and notify for a human task."""
        task = HumanTask(
            id=str(uuid.uuid4()),
            prompt=place.prompt,
            options=place.options,
            context=context or {},
            timeout_seconds=place.timeout_seconds,
            escalation_action=place.escalation_action,
            assigned_to=place.assigned_to
        )
        
        self.tasks[task.id] = task
        self.place_to_task[place.name] = task.id
        
        # Send notifications
        await self._notify_task(task)
        
        return task
    
    async def _notify_task(self, task: HumanTask) -> None:
        """Send notifications for a task."""
        task.status = HumanTaskStatus.NOTIFIED
        task.notified_at = time.time()
        
        for channel in self.notification_channels:
            try:
                await channel.send_notification(task)
            except Exception as e:
                logger.error(f"Notification channel failed: {e}")
    
    def respond(self, task_id: str, response: str, user_id: str = "unknown") -> bool:
        """Process a human response to a task."""
        if task_id not in self.tasks:
            logger.error(f"Unknown task ID: {task_id}")
            return False
            
        task = self.tasks[task_id]
        
        if task.status != HumanTaskStatus.NOTIFIED:
            logger.error(f"Task {task_id} not in notified state: {task.status}")
            return False
            
        if response not in task.options:
            logger.error(f"Invalid response '{response}'. Options: {task.options}")
            return False
        
        # Record response
        human_response = HumanResponse(
            task_id=task_id,
            user_id=user_id,
            response=response
        )
        
        task.response = human_response
        task.status = HumanTaskStatus.COMPLETED
        task.completed_at = time.time()
        
        # Notify handlers
        for handler in self.response_handlers:
            try:
                handler(human_response)
            except Exception as e:
                logger.error(f"Response handler failed: {e}")
        
        logger.info(f"Human task {task_id} completed with response: {response}")
        return True
    
    def get_task_for_place(self, place_name: str) -> Optional[HumanTask]:
        """Get the active task for a place."""
        task_id = self.place_to_task.get(place_name)
        return self.tasks.get(task_id) if task_id else None
    
    def check_timeouts(self) -> List[HumanTask]:
        """Check for expired tasks and handle timeouts."""
        expired_tasks = []
        
        for task in self.tasks.values():
            if task.status == HumanTaskStatus.NOTIFIED and task.is_expired:
                task.status = HumanTaskStatus.TIMEOUT
                expired_tasks.append(task)
                logger.warning(f"Human task {task.id} expired after {task.timeout_seconds}s")
        
        return expired_tasks
    
    def get_pending_tasks(self) -> List[HumanTask]:
        """Get all pending human tasks."""
        return [
            task for task in self.tasks.values()
            if task.status in [HumanTaskStatus.PENDING, HumanTaskStatus.NOTIFIED]
        ]


# Convenience functions
def create_human_approval_workflow():
    """Create a simple approval workflow pattern."""
    from obvian.core import PetriNet
    
    net = PetriNet("approval_workflow")
    
    # Places
    net.add_place("request_submitted", tokens=1)
    net.add_place("pending_approval")
    net.add_place("approved")
    net.add_place("rejected")
    
    # Human approval place
    approval_place = HumanPlace(
        name="pending_approval",
        prompt="Please review this request and choose an action:",
        options=["approve", "reject"],
        timeout_seconds=3600,  # 1 hour
        assigned_to="manager"
    )
    net.places["pending_approval"] = approval_place
    
    # Transitions
    net.add_transition(
        "submit_for_approval",
        inputs=["request_submitted"],
        outputs=["pending_approval"]
    )
    
    # Human response transitions
    approve_transition = HumanTransition(
        name="approve_request",
        human_place=approval_place,
        response_value="approve",
        input_places=[approval_place],
        output_places=[net.places["approved"]]
    )
    
    reject_transition = HumanTransition(
        name="reject_request", 
        human_place=approval_place,
        response_value="reject",
        input_places=[approval_place],
        output_places=[net.places["rejected"]]
    )
    
    net.transitions["approve_request"] = approve_transition
    net.transitions["reject_request"] = reject_transition
    
    return net


# Initialize default gateway with log notifications
def setup_default_gateway():
    """Set up a default human gateway with log notifications."""
    gateway = HumanGateway.instance()
    gateway.add_notification_channel(LogNotificationChannel())
    return gateway