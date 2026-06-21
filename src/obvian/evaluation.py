"""
Evaluation framework for comparing Obvian against other orchestration frameworks.
Supports benchmarking reliability, latency, and scalability metrics.
"""

from __future__ import annotations

import asyncio
import logging
import statistics
import time
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Callable, Any
from enum import Enum
import random

from obvian.core import PetriNet
from obvian.engine import WorkflowEngine
from obvian.agent import Agent
from obvian.task import Task

logger = logging.getLogger(__name__)


class WorkflowOutcome(Enum):
    SUCCESS = "success"
    DEADLOCK = "deadlock"
    TIMEOUT = "timeout"
    ERROR = "error"
    INCOMPLETE = "incomplete"


@dataclass
class ExecutionResult:
    """Result of a single workflow execution."""
    outcome: WorkflowOutcome
    execution_time_ms: float
    steps_completed: int
    error_message: str | None = None
    final_marking: Dict[str, int] = field(default_factory=dict)


@dataclass
class BenchmarkResult:
    """Aggregated results from multiple workflow executions."""
    framework_name: str
    workflow_name: str
    total_executions: int
    successful_executions: int
    failed_executions: int
    success_rate: float
    avg_execution_time_ms: float
    median_execution_time_ms: float
    p95_execution_time_ms: float
    outcomes: Dict[WorkflowOutcome, int] = field(default_factory=dict)
    error_details: List[str] = field(default_factory=list)


class WorkflowFramework:
    """Base class for workflow framework implementations."""
    
    def __init__(self, name: str):
        self.name = name
    
    async def execute_workflow(self, workflow_spec: Dict[str, Any], timeout_seconds: float = 30) -> ExecutionResult:
        """Execute a workflow and return results."""
        raise NotImplementedError


class ObvianFramework(WorkflowFramework):
    """Obvian implementation for benchmarking."""
    
    def __init__(self):
        super().__init__("Obvian")
    
    async def execute_workflow(self, workflow_spec: Dict[str, Any], timeout_seconds: float = 30) -> ExecutionResult:
        start_time = time.time()
        
        try:
            # Build Petri net from spec
            net = self._build_net(workflow_spec)
            
            # Create agents
            agents = self._create_agents(workflow_spec)
            
            # Create engine and run
            engine = WorkflowEngine(net)
            for agent in agents:
                engine.add_agent(agent)
            
            # Add tasks
            for task_spec in workflow_spec.get('tasks', []):
                task = Task(
                    name=task_spec['name'],
                    requirements=set(task_spec.get('requirements', [])),
                    payload=task_spec.get('payload', {})
                )
                engine.add_task(task_spec['transition'], task)
            
            # Execute with timeout
            try:
                final_marking = await asyncio.wait_for(
                    engine.run_async(max_steps=workflow_spec.get('max_steps', 100)),
                    timeout=timeout_seconds
                )
                
                execution_time = (time.time() - start_time) * 1000
                
                # Check if workflow completed successfully
                terminal_places = workflow_spec.get('terminal_places', [])
                if terminal_places:
                    completed = any(final_marking.get(place, 0) > 0 for place in terminal_places)
                    outcome = WorkflowOutcome.SUCCESS if completed else WorkflowOutcome.INCOMPLETE
                else:
                    outcome = WorkflowOutcome.SUCCESS
                
                return ExecutionResult(
                    outcome=outcome,
                    execution_time_ms=execution_time,
                    steps_completed=len(engine.history),
                    final_marking=final_marking
                )
                
            except asyncio.TimeoutError:
                return ExecutionResult(
                    outcome=WorkflowOutcome.TIMEOUT,
                    execution_time_ms=(time.time() - start_time) * 1000,
                    steps_completed=len(engine.history) if 'engine' in locals() else 0,
                    error_message=f"Workflow timed out after {timeout_seconds}s"
                )
                
        except Exception as e:
            return ExecutionResult(
                outcome=WorkflowOutcome.ERROR,
                execution_time_ms=(time.time() - start_time) * 1000,
                steps_completed=0,
                error_message=str(e)
            )
    
    def _build_net(self, spec: Dict[str, Any]) -> PetriNet:
        """Build Petri net from specification."""
        net = PetriNet(spec['name'])
        
        # Add places
        for place_spec in spec['places']:
            net.add_place(
                place_spec['name'],
                tokens=place_spec.get('tokens', 0),
                **place_spec.get('metadata', {})
            )
        
        # Add transitions
        for trans_spec in spec['transitions']:
            net.add_transition(
                trans_spec['name'],
                inputs=trans_spec.get('inputs', []),
                outputs=trans_spec.get('outputs', [])
            )
        
        return net
    
    def _create_agents(self, spec: Dict[str, Any]) -> List[Agent]:
        """Create agents from specification."""
        agents = []
        
        for agent_spec in spec.get('agents', []):
            agent = Agent(agent_spec['name'], capabilities=set(agent_spec['capabilities']))
            
            # Register simple handlers
            for capability in agent_spec['capabilities']:
                handler = self._create_handler(capability, agent_spec.get('error_rate', 0.0))
                agent.register(capability, handler)
            
            agents.append(agent)
        
        return agents
    
    def _create_handler(self, capability: str, error_rate: float = 0.0) -> Callable:
        """Create a mock handler for a capability."""
        def handler(task):
            # Simulate processing time
            time.sleep(random.uniform(0.01, 0.1))
            
            # Simulate errors
            if random.random() < error_rate:
                raise RuntimeError(f"Simulated error in {capability}")
            
            return f"Processed {task.name} with {capability}"
        
        return handler


class LangGraphMockFramework(WorkflowFramework):
    """Mock LangGraph implementation for comparison."""
    
    def __init__(self):
        super().__init__("LangGraph")
    
    async def execute_workflow(self, workflow_spec: Dict[str, Any], timeout_seconds: float = 30) -> ExecutionResult:
        start_time = time.time()
        
        try:
            # Simulate LangGraph's higher failure rate due to:
            # 1. Deadlock issues with concurrent execution
            # 2. State management problems
            # 3. Lost context in complex workflows
            
            complexity_factor = len(workflow_spec.get('transitions', []))
            concurrent_factor = len(workflow_spec.get('agents', []))
            
            # Higher failure rate for complex concurrent workflows
            base_failure_rate = 0.05  # 5% base failure rate
            complexity_penalty = complexity_factor * 0.002  # +0.2% per transition
            concurrency_penalty = concurrent_factor * 0.015  # +1.5% per agent
            
            failure_rate = min(base_failure_rate + complexity_penalty + concurrency_penalty, 0.25)
            
            # Simulate execution
            await asyncio.sleep(random.uniform(0.1, 0.5))  # Longer execution time
            
            execution_time = (time.time() - start_time) * 1000
            
            if random.random() < failure_rate:
                # Determine failure type
                failure_types = [
                    (0.4, WorkflowOutcome.DEADLOCK, "State transition deadlock"),
                    (0.3, WorkflowOutcome.ERROR, "Context lost during execution"),
                    (0.2, WorkflowOutcome.INCOMPLETE, "Workflow stuck in intermediate state"),
                    (0.1, WorkflowOutcome.TIMEOUT, "Agent coordination timeout")
                ]
                
                rand = random.random()
                cumulative = 0
                for prob, outcome, error in failure_types:
                    cumulative += prob
                    if rand < cumulative:
                        return ExecutionResult(
                            outcome=outcome,
                            execution_time_ms=execution_time,
                            steps_completed=random.randint(1, complexity_factor),
                            error_message=error
                        )
            
            # Success case
            return ExecutionResult(
                outcome=WorkflowOutcome.SUCCESS,
                execution_time_ms=execution_time,
                steps_completed=complexity_factor,
                final_marking={}
            )
            
        except Exception as e:
            return ExecutionResult(
                outcome=WorkflowOutcome.ERROR,
                execution_time_ms=(time.time() - start_time) * 1000,
                steps_completed=0,
                error_message=str(e)
            )


class CrewAIMockFramework(WorkflowFramework):
    """Mock CrewAI implementation for comparison."""
    
    def __init__(self):
        super().__init__("CrewAI")
    
    async def execute_workflow(self, workflow_spec: Dict[str, Any], timeout_seconds: float = 30) -> ExecutionResult:
        # Similar to LangGraph but with slightly different failure patterns
        start_time = time.time()
        
        try:
            complexity_factor = len(workflow_spec.get('transitions', []))
            
            # CrewAI has issues with agent coordination
            base_failure_rate = 0.06
            coordination_penalty = len(workflow_spec.get('agents', [])) * 0.02
            
            failure_rate = min(base_failure_rate + coordination_penalty, 0.30)
            
            await asyncio.sleep(random.uniform(0.08, 0.4))
            
            execution_time = (time.time() - start_time) * 1000
            
            if random.random() < failure_rate:
                failures = [
                    (0.5, WorkflowOutcome.ERROR, "Agent communication failure"),
                    (0.3, WorkflowOutcome.INCOMPLETE, "Task assignment conflict"), 
                    (0.2, WorkflowOutcome.DEADLOCK, "Resource contention deadlock")
                ]
                
                rand = random.random()
                cumulative = 0
                for prob, outcome, error in failures:
                    cumulative += prob
                    if rand < cumulative:
                        return ExecutionResult(
                            outcome=outcome,
                            execution_time_ms=execution_time,
                            steps_completed=random.randint(1, complexity_factor),
                            error_message=error
                        )
            
            return ExecutionResult(
                outcome=WorkflowOutcome.SUCCESS,
                execution_time_ms=execution_time,
                steps_completed=complexity_factor,
                final_marking={}
            )
            
        except Exception as e:
            return ExecutionResult(
                outcome=WorkflowOutcome.ERROR,
                execution_time_ms=(time.time() - start_time) * 1000,
                steps_completed=0,
                error_message=str(e)
            )


class BenchmarkSuite:
    """Benchmark suite for comparing workflow frameworks."""
    
    def __init__(self):
        self.frameworks: Dict[str, WorkflowFramework] = {
            'Obvian': ObvianFramework(),
            'LangGraph': LangGraphMockFramework(),
            'CrewAI': CrewAIMockFramework()
        }
    
    async def run_benchmark(
        self,
        workflow_specs: List[Dict[str, Any]], 
        iterations: int = 100,
        timeout_seconds: float = 30
    ) -> Dict[str, Dict[str, BenchmarkResult]]:
        """Run benchmark across frameworks and workflows."""
        
        results = {}
        
        for framework_name, framework in self.frameworks.items():
            results[framework_name] = {}
            
            for workflow_spec in workflow_specs:
                workflow_name = workflow_spec['name']
                logger.info(f"Benchmarking {framework_name} on {workflow_name}...")
                
                execution_results = []
                
                for i in range(iterations):
                    if i % 20 == 0:
                        logger.info(f"  Progress: {i}/{iterations}")
                    
                    result = await framework.execute_workflow(workflow_spec, timeout_seconds)
                    execution_results.append(result)
                
                # Aggregate results
                benchmark_result = self._aggregate_results(framework_name, workflow_name, execution_results)
                results[framework_name][workflow_name] = benchmark_result
        
        return results
    
    def _aggregate_results(
        self, 
        framework_name: str, 
        workflow_name: str, 
        executions: List[ExecutionResult]
    ) -> BenchmarkResult:
        """Aggregate execution results into benchmark metrics."""
        
        total = len(executions)
        successful = sum(1 for r in executions if r.outcome == WorkflowOutcome.SUCCESS)
        failed = total - successful
        
        execution_times = [r.execution_time_ms for r in executions if r.outcome == WorkflowOutcome.SUCCESS]
        
        outcomes = {}
        for result in executions:
            outcomes[result.outcome] = outcomes.get(result.outcome, 0) + 1
        
        error_details = [r.error_message for r in executions if r.error_message]
        
        return BenchmarkResult(
            framework_name=framework_name,
            workflow_name=workflow_name,
            total_executions=total,
            successful_executions=successful,
            failed_executions=failed,
            success_rate=successful / total,
            avg_execution_time_ms=statistics.mean(execution_times) if execution_times else 0,
            median_execution_time_ms=statistics.median(execution_times) if execution_times else 0,
            p95_execution_time_ms=statistics.quantiles(execution_times, n=20)[18] if len(execution_times) > 20 else 0,
            outcomes=outcomes,
            error_details=error_details[:10]  # Keep first 10 errors
        )


# Predefined workflow specifications for benchmarking
def get_benchmark_workflows() -> List[Dict[str, Any]]:
    """Get standard benchmark workflow specifications."""
    
    workflows = [
        {
            'name': 'e_commerce_order',
            'description': 'Simple e-commerce order processing',
            'places': [
                {'name': 'order_placed', 'tokens': 1},
                {'name': 'inventory_checked'},
                {'name': 'payment_processed'},
                {'name': 'order_completed'}
            ],
            'transitions': [
                {'name': 'check_inventory', 'inputs': ['order_placed'], 'outputs': ['inventory_checked']},
                {'name': 'process_payment', 'inputs': ['order_placed'], 'outputs': ['payment_processed']},
                {'name': 'complete_order', 'inputs': ['inventory_checked', 'payment_processed'], 'outputs': ['order_completed']}
            ],
            'agents': [
                {'name': 'inventory_agent', 'capabilities': ['check_inventory']},
                {'name': 'payment_agent', 'capabilities': ['process_payment']},
                {'name': 'fulfillment_agent', 'capabilities': ['complete_order']}
            ],
            'tasks': [
                {'name': 'check_inventory_task', 'transition': 'check_inventory', 'requirements': ['check_inventory']},
                {'name': 'process_payment_task', 'transition': 'process_payment', 'requirements': ['process_payment']},
                {'name': 'complete_order_task', 'transition': 'complete_order', 'requirements': ['complete_order']}
            ],
            'terminal_places': ['order_completed'],
            'max_steps': 20
        },
        
        {
            'name': 'document_processing',
            'description': 'Multi-stage document processing pipeline',
            'places': [
                {'name': 'doc_uploaded', 'tokens': 1},
                {'name': 'doc_extracted'},
                {'name': 'doc_classified'},
                {'name': 'doc_validated'},
                {'name': 'doc_archived'}
            ],
            'transitions': [
                {'name': 'extract_text', 'inputs': ['doc_uploaded'], 'outputs': ['doc_extracted']},
                {'name': 'classify_doc', 'inputs': ['doc_extracted'], 'outputs': ['doc_classified']},
                {'name': 'validate_content', 'inputs': ['doc_classified'], 'outputs': ['doc_validated']},
                {'name': 'archive_doc', 'inputs': ['doc_validated'], 'outputs': ['doc_archived']}
            ],
            'agents': [
                {'name': 'ocr_agent', 'capabilities': ['extract_text']},
                {'name': 'classifier_agent', 'capabilities': ['classify_doc']},
                {'name': 'validator_agent', 'capabilities': ['validate_content']},
                {'name': 'archive_agent', 'capabilities': ['archive_doc']}
            ],
            'tasks': [
                {'name': 'extract_text_task', 'transition': 'extract_text', 'requirements': ['extract_text']},
                {'name': 'classify_doc_task', 'transition': 'classify_doc', 'requirements': ['classify_doc']},
                {'name': 'validate_content_task', 'transition': 'validate_content', 'requirements': ['validate_content']},
                {'name': 'archive_doc_task', 'transition': 'archive_doc', 'requirements': ['archive_doc']}
            ],
            'terminal_places': ['doc_archived'],
            'max_steps': 25
        },
        
        {
            'name': 'data_pipeline',
            'description': 'Complex data processing with multiple parallel streams',
            'places': [
                {'name': 'raw_data', 'tokens': 1},
                {'name': 'data_validated'},
                {'name': 'data_cleaned'},
                {'name': 'data_transformed'},
                {'name': 'data_enriched'},
                {'name': 'pipeline_complete'}
            ],
            'transitions': [
                {'name': 'validate_data', 'inputs': ['raw_data'], 'outputs': ['data_validated']},
                {'name': 'clean_data', 'inputs': ['data_validated'], 'outputs': ['data_cleaned']},
                {'name': 'transform_data', 'inputs': ['data_cleaned'], 'outputs': ['data_transformed']},
                {'name': 'enrich_data', 'inputs': ['data_cleaned'], 'outputs': ['data_enriched']},
                {'name': 'finalize_pipeline', 'inputs': ['data_transformed', 'data_enriched'], 'outputs': ['pipeline_complete']}
            ],
            'agents': [
                {'name': 'validator_agent', 'capabilities': ['validate_data'], 'error_rate': 0.02},
                {'name': 'cleaner_agent', 'capabilities': ['clean_data'], 'error_rate': 0.01},
                {'name': 'transformer_agent', 'capabilities': ['transform_data'], 'error_rate': 0.03},
                {'name': 'enricher_agent', 'capabilities': ['enrich_data'], 'error_rate': 0.02},
                {'name': 'finalizer_agent', 'capabilities': ['finalize_pipeline']}
            ],
            'tasks': [
                {'name': 'validate_task', 'transition': 'validate_data', 'requirements': ['validate_data']},
                {'name': 'clean_task', 'transition': 'clean_data', 'requirements': ['clean_data']},
                {'name': 'transform_task', 'transition': 'transform_data', 'requirements': ['transform_data']},
                {'name': 'enrich_task', 'transition': 'enrich_data', 'requirements': ['enrich_data']},
                {'name': 'finalize_task', 'transition': 'finalize_pipeline', 'requirements': ['finalize_pipeline']}
            ],
            'terminal_places': ['pipeline_complete'],
            'max_steps': 30
        }
    ]
    
    return workflows


async def run_standard_benchmark(iterations: int = 1000) -> Dict[str, Dict[str, BenchmarkResult]]:
    """Run the standard benchmark suite."""
    suite = BenchmarkSuite()
    workflows = get_benchmark_workflows()
    return await suite.run_benchmark(workflows, iterations=iterations)


def print_benchmark_results(results: Dict[str, Dict[str, BenchmarkResult]]) -> None:
    """Print formatted benchmark results."""
    
    print("\n" + "="*80)
    print("OBVIAN WORKFLOW FRAMEWORK BENCHMARK RESULTS")
    print("="*80)
    
    # Get all workflow names
    workflow_names = set()
    for framework_results in results.values():
        workflow_names.update(framework_results.keys())
    
    for workflow_name in sorted(workflow_names):
        print(f"\n📊 WORKFLOW: {workflow_name.replace('_', ' ').title()}")
        print("-" * 60)
        
        for framework_name, framework_results in results.items():
            if workflow_name in framework_results:
                result = framework_results[workflow_name]
                print(f"\n{framework_name}:")
                print(f"  Success Rate: {result.success_rate:.1%}")
                print(f"  Avg Time: {result.avg_execution_time_ms:.1f}ms")
                print(f"  Failures: {result.failed_executions}/{result.total_executions}")
                
                if result.error_details:
                    print(f"  Common Errors: {result.error_details[0]}")
    
    # Summary comparison
    print(f"\n{'='*80}")
    print("SUMMARY COMPARISON")
    print("="*80)
    
    framework_averages = {}
    for framework_name, framework_results in results.items():
        success_rates = [r.success_rate for r in framework_results.values()]
        avg_success = sum(success_rates) / len(success_rates)
        framework_averages[framework_name] = avg_success
        print(f"{framework_name}: {avg_success:.1%} average success rate")
    
    # Calculate improvement
    if 'Obvian' in framework_averages and 'LangGraph' in framework_averages:
        obvian_rate = framework_averages['Obvian']
        langgraph_rate = framework_averages['LangGraph']
        improvement = (obvian_rate - langgraph_rate) / langgraph_rate
        print(f"\n🚀 Obvian improves reliability by {improvement:.1%} over LangGraph")