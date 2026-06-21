"""
Persistence layer for durable workflow execution.
Supports PostgreSQL backend with WAL-based consistency.
"""

from __future__ import annotations

import json
import logging
import time
import uuid
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional
from contextlib import asynccontextmanager

logger = logging.getLogger(__name__)


@dataclass
class WorkflowCheckpoint:
    """A persistent checkpoint of workflow state."""
    id: str
    workflow_id: str
    marking: Dict[str, int]
    transition_history: List[str]
    metadata: Dict[str, Any]
    created_at: float = field(default_factory=time.time)


@dataclass 
class TransitionLog:
    """Log entry for a transition firing."""
    id: str
    workflow_id: str
    transition_name: str
    before_marking: Dict[str, int]
    after_marking: Dict[str, int]
    agent_id: str | None = None
    task_result: Any = None
    timestamp: float = field(default_factory=time.time)
    duration_ms: float = 0


class PersistenceBackend:
    """Base class for persistence backends."""
    
    async def save_checkpoint(self, checkpoint: WorkflowCheckpoint) -> None:
        raise NotImplementedError
    
    async def load_checkpoint(self, workflow_id: str) -> Optional[WorkflowCheckpoint]:
        raise NotImplementedError
    
    async def log_transition(self, entry: TransitionLog) -> None:
        raise NotImplementedError
    
    async def get_transition_history(self, workflow_id: str) -> List[TransitionLog]:
        raise NotImplementedError


class PostgreSQLBackend(PersistenceBackend):
    """PostgreSQL-based persistence with WAL consistency."""
    
    def __init__(self, connection_string: str):
        self.connection_string = connection_string
        self._pool = None
    
    async def initialize(self) -> None:
        """Initialize database connection and create tables."""
        try:
            import asyncpg
        except ImportError:
            raise ImportError("PostgreSQL backend requires 'asyncpg'. Install with: pip install asyncpg")
        
        self._pool = await asyncpg.create_pool(self.connection_string)
        await self._create_tables()
    
    async def _create_tables(self) -> None:
        """Create required database tables."""
        async with self._pool.acquire() as conn:
            await conn.execute('''
                CREATE TABLE IF NOT EXISTS workflow_checkpoints (
                    id TEXT PRIMARY KEY,
                    workflow_id TEXT NOT NULL,
                    marking JSONB NOT NULL,
                    transition_history JSONB NOT NULL,
                    metadata JSONB NOT NULL,
                    created_at TIMESTAMP NOT NULL DEFAULT NOW()
                );
                
                CREATE INDEX IF NOT EXISTS idx_workflow_checkpoints_workflow_id 
                ON workflow_checkpoints(workflow_id);
                
                CREATE INDEX IF NOT EXISTS idx_workflow_checkpoints_created_at 
                ON workflow_checkpoints(created_at);
            ''')
            
            await conn.execute('''
                CREATE TABLE IF NOT EXISTS transition_logs (
                    id TEXT PRIMARY KEY,
                    workflow_id TEXT NOT NULL,
                    transition_name TEXT NOT NULL,
                    before_marking JSONB NOT NULL,
                    after_marking JSONB NOT NULL,
                    agent_id TEXT,
                    task_result JSONB,
                    timestamp TIMESTAMP NOT NULL DEFAULT NOW(),
                    duration_ms FLOAT NOT NULL DEFAULT 0
                );
                
                CREATE INDEX IF NOT EXISTS idx_transition_logs_workflow_id 
                ON transition_logs(workflow_id);
                
                CREATE INDEX IF NOT EXISTS idx_transition_logs_timestamp 
                ON transition_logs(timestamp);
            ''')
    
    async def save_checkpoint(self, checkpoint: WorkflowCheckpoint) -> None:
        """Save workflow checkpoint to PostgreSQL."""
        async with self._pool.acquire() as conn:
            await conn.execute('''
                INSERT INTO workflow_checkpoints 
                (id, workflow_id, marking, transition_history, metadata, created_at)
                VALUES ($1, $2, $3, $4, $5, $6)
                ON CONFLICT (id) DO UPDATE SET
                    marking = EXCLUDED.marking,
                    transition_history = EXCLUDED.transition_history,
                    metadata = EXCLUDED.metadata,
                    created_at = EXCLUDED.created_at
            ''', 
                checkpoint.id,
                checkpoint.workflow_id, 
                json.dumps(checkpoint.marking),
                json.dumps(checkpoint.transition_history),
                json.dumps(checkpoint.metadata),
                checkpoint.created_at
            )
    
    async def load_checkpoint(self, workflow_id: str) -> Optional[WorkflowCheckpoint]:
        """Load latest checkpoint for workflow."""
        async with self._pool.acquire() as conn:
            row = await conn.fetchrow('''
                SELECT id, workflow_id, marking, transition_history, metadata, 
                       EXTRACT(epoch FROM created_at) as created_at
                FROM workflow_checkpoints
                WHERE workflow_id = $1
                ORDER BY created_at DESC
                LIMIT 1
            ''', workflow_id)
            
            if not row:
                return None
                
            return WorkflowCheckpoint(
                id=row['id'],
                workflow_id=row['workflow_id'],
                marking=json.loads(row['marking']),
                transition_history=json.loads(row['transition_history']),
                metadata=json.loads(row['metadata']),
                created_at=row['created_at']
            )
    
    async def log_transition(self, entry: TransitionLog) -> None:
        """Log transition execution."""
        async with self._pool.acquire() as conn:
            await conn.execute('''
                INSERT INTO transition_logs 
                (id, workflow_id, transition_name, before_marking, after_marking, 
                 agent_id, task_result, timestamp, duration_ms)
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9)
            ''',
                entry.id,
                entry.workflow_id,
                entry.transition_name,
                json.dumps(entry.before_marking),
                json.dumps(entry.after_marking),
                entry.agent_id,
                json.dumps(entry.task_result) if entry.task_result else None,
                entry.timestamp,
                entry.duration_ms
            )
    
    async def get_transition_history(self, workflow_id: str) -> List[TransitionLog]:
        """Get transition history for workflow."""
        async with self._pool.acquire() as conn:
            rows = await conn.fetch('''
                SELECT id, workflow_id, transition_name, before_marking, after_marking,
                       agent_id, task_result, EXTRACT(epoch FROM timestamp) as timestamp, 
                       duration_ms
                FROM transition_logs
                WHERE workflow_id = $1
                ORDER BY timestamp ASC
            ''', workflow_id)
            
            return [
                TransitionLog(
                    id=row['id'],
                    workflow_id=row['workflow_id'],
                    transition_name=row['transition_name'],
                    before_marking=json.loads(row['before_marking']),
                    after_marking=json.loads(row['after_marking']),
                    agent_id=row['agent_id'],
                    task_result=json.loads(row['task_result']) if row['task_result'] else None,
                    timestamp=row['timestamp'],
                    duration_ms=row['duration_ms']
                )
                for row in rows
            ]

    async def close(self) -> None:
        """Close database connections."""
        if self._pool:
            await self._pool.close()


class MemoryBackend(PersistenceBackend):
    """In-memory persistence backend for testing."""
    
    def __init__(self):
        self.checkpoints: Dict[str, WorkflowCheckpoint] = {}
        self.transition_logs: List[TransitionLog] = []
    
    async def save_checkpoint(self, checkpoint: WorkflowCheckpoint) -> None:
        # Store by workflow_id, keeping only latest
        self.checkpoints[checkpoint.workflow_id] = checkpoint
    
    async def load_checkpoint(self, workflow_id: str) -> Optional[WorkflowCheckpoint]:
        return self.checkpoints.get(workflow_id)
    
    async def log_transition(self, entry: TransitionLog) -> None:
        self.transition_logs.append(entry)
    
    async def get_transition_history(self, workflow_id: str) -> List[TransitionLog]:
        return [log for log in self.transition_logs if log.workflow_id == workflow_id]


class DurableWorkflowEngine:
    """Enhanced workflow engine with persistence and recovery."""
    
    def __init__(self, net, backend: PersistenceBackend, workflow_id: str = None):
        from obvian.engine import WorkflowEngine
        self.engine = WorkflowEngine(net)
        self.backend = backend
        self.workflow_id = workflow_id or str(uuid.uuid4())
        self.checkpoint_interval = 1  # Checkpoint after every N transitions
        self.transition_count = 0
    
    async def initialize(self) -> None:
        """Initialize persistence backend."""
        if hasattr(self.backend, 'initialize'):
            await self.backend.initialize()
    
    async def recover_from_checkpoint(self) -> bool:
        """Recover workflow state from latest checkpoint."""
        checkpoint = await self.backend.load_checkpoint(self.workflow_id)
        
        if not checkpoint:
            logger.info(f"No checkpoint found for workflow {self.workflow_id}")
            return False
        
        # Restore marking
        for place_name, tokens in checkpoint.marking.items():
            if place_name in self.engine.net.places:
                self.engine.net.places[place_name].tokens = tokens
        
        # Restore history
        self.engine.history = checkpoint.transition_history.copy()
        self.transition_count = len(self.engine.history)
        
        logger.info(f"Recovered workflow {self.workflow_id} from checkpoint with {len(self.engine.history)} transitions")
        return True
    
    async def step(self) -> bool:
        """Execute one step with persistence."""
        enabled = self.engine.net.enabled_transitions()
        if not enabled:
            return False
        
        transition = enabled[0]
        before_marking = self.engine.net.marking().copy()
        start_time = time.time()
        
        # Execute transition
        result = self.engine._fire(transition)
        
        # Log transition
        after_marking = self.engine.net.marking()
        duration_ms = (time.time() - start_time) * 1000
        
        log_entry = TransitionLog(
            id=str(uuid.uuid4()),
            workflow_id=self.workflow_id,
            transition_name=transition.name,
            before_marking=before_marking,
            after_marking=after_marking,
            duration_ms=duration_ms
        )
        
        await self.backend.log_transition(log_entry)
        
        # Checkpoint if needed
        self.transition_count += 1
        if self.transition_count % self.checkpoint_interval == 0:
            await self._create_checkpoint()
        
        return True
    
    async def run(self, max_steps: int = None) -> Dict[str, int]:
        """Run workflow with persistence."""
        await self.recover_from_checkpoint()
        
        limit = max_steps or self.engine.max_steps
        steps = 0
        
        while steps < limit:
            if not await self.step():
                break
            steps += 1
        
        # Final checkpoint
        await self._create_checkpoint()
        
        logger.info(f"Durable workflow {self.workflow_id} completed after {steps} steps")
        return self.engine.net.marking()
    
    async def _create_checkpoint(self) -> None:
        """Create a checkpoint of current state."""
        checkpoint = WorkflowCheckpoint(
            id=str(uuid.uuid4()),
            workflow_id=self.workflow_id,
            marking=self.engine.net.marking(),
            transition_history=self.engine.history.copy(),
            metadata={}
        )
        
        await self.backend.save_checkpoint(checkpoint)
        logger.debug(f"Created checkpoint for workflow {self.workflow_id}")
    
    async def get_audit_trail(self) -> List[TransitionLog]:
        """Get complete audit trail for workflow."""
        return await self.backend.get_transition_history(self.workflow_id)


# Convenience functions
async def create_durable_engine(net, connection_string: str = None, workflow_id: str = None):
    """Create a durable workflow engine with PostgreSQL backend."""
    if connection_string:
        backend = PostgreSQLBackend(connection_string)
    else:
        backend = MemoryBackend()
        
    engine = DurableWorkflowEngine(net, backend, workflow_id)
    await engine.initialize()
    return engine


@asynccontextmanager
async def durable_workflow_session(net, connection_string: str = None):
    """Context manager for durable workflow execution."""
    engine = await create_durable_engine(net, connection_string)
    try:
        yield engine
    finally:
        if hasattr(engine.backend, 'close'):
            await engine.backend.close()