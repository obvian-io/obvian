"""Tests for evaluation and benchmarking functionality."""

import pytest
import asyncio
from obvian.evaluation import (
    ObvianFramework, LangGraphMockFramework, CrewAIMockFramework,
    BenchmarkSuite, WorkflowOutcome, ExecutionResult, BenchmarkResult,
    get_benchmark_workflows
)


class TestWorkflowFrameworks:
    @pytest.mark.asyncio
    async def test_obvian_framework_execution(self):
        """Test that Obvian framework can execute workflows."""
        framework = ObvianFramework()
        
        workflow_spec = {
            'name': 'simple_test',
            'places': [
                {'name': 'start', 'tokens': 1},
                {'name': 'end'}
            ],
            'transitions': [
                {'name': 'process', 'inputs': ['start'], 'outputs': ['end']}
            ],
            'agents': [
                {'name': 'worker', 'capabilities': ['process_data']}
            ],
            'tasks': [
                {'name': 'process_task', 'transition': 'process', 'requirements': ['process_data']}
            ],
            'terminal_places': ['end'],
            'max_steps': 10
        }
        
        result = await framework.execute_workflow(workflow_spec, timeout_seconds=5)
        
        assert isinstance(result, ExecutionResult)
        assert result.execution_time_ms > 0
    
    @pytest.mark.asyncio
    async def test_mock_framework_reliability_differences(self):
        """Test that mock frameworks show different reliability patterns."""
        obvian = ObvianFramework()
        langgraph = LangGraphMockFramework()
        crewai = CrewAIMockFramework()
        
        # Create a complex workflow that should trigger failures in mock frameworks
        complex_workflow = {
            'name': 'complex_test',
            'places': [
                {'name': 'start', 'tokens': 1},
                {'name': 'step1'}, {'name': 'step2'}, {'name': 'step3'}, {'name': 'step4'},
                {'name': 'end'}
            ],
            'transitions': [
                {'name': 't1', 'inputs': ['start'], 'outputs': ['step1']},
                {'name': 't2', 'inputs': ['step1'], 'outputs': ['step2']},
                {'name': 't3', 'inputs': ['step2'], 'outputs': ['step3']},
                {'name': 't4', 'inputs': ['step3'], 'outputs': ['step4']},
                {'name': 't5', 'inputs': ['step4'], 'outputs': ['end']}
            ],
            'agents': [
                {'name': 'agent1', 'capabilities': ['cap1']},
                {'name': 'agent2', 'capabilities': ['cap2']},
                {'name': 'agent3', 'capabilities': ['cap3']},
                {'name': 'agent4', 'capabilities': ['cap4']},
                {'name': 'agent5', 'capabilities': ['cap5']}
            ],
            'tasks': [
                {'name': 'task1', 'transition': 't1', 'requirements': ['cap1']},
                {'name': 'task2', 'transition': 't2', 'requirements': ['cap2']},
                {'name': 'task3', 'transition': 't3', 'requirements': ['cap3']},
                {'name': 'task4', 'transition': 't4', 'requirements': ['cap4']},
                {'name': 'task5', 'transition': 't5', 'requirements': ['cap5']}
            ],
            'terminal_places': ['end']
        }
        
        # Run multiple times to see reliability differences
        obvian_results = []
        langgraph_results = []
        crewai_results = []
        
        for _ in range(20):  # Small sample for test speed
            obvian_results.append(await obvian.execute_workflow(complex_workflow))
            langgraph_results.append(await langgraph.execute_workflow(complex_workflow))
            crewai_results.append(await crewai.execute_workflow(complex_workflow))
        
        # Obvian should have higher success rate
        obvian_success = sum(1 for r in obvian_results if r.outcome == WorkflowOutcome.SUCCESS)
        langgraph_success = sum(1 for r in langgraph_results if r.outcome == WorkflowOutcome.SUCCESS)
        crewai_success = sum(1 for r in crewai_results if r.outcome == WorkflowOutcome.SUCCESS)
        
        # Obvian should be more reliable than mocks
        assert obvian_success >= langgraph_success
        assert obvian_success >= crewai_success
    
    @pytest.mark.asyncio
    async def test_framework_timeout_handling(self):
        """Test framework timeout handling."""
        framework = ObvianFramework()
        
        workflow_spec = {
            'name': 'timeout_test',
            'places': [{'name': 'start', 'tokens': 1}, {'name': 'end'}],
            'transitions': [{'name': 'slow_process', 'inputs': ['start'], 'outputs': ['end']}],
            'agents': [{'name': 'slow_agent', 'capabilities': ['slow_work']}],
            'tasks': [{'name': 'slow_task', 'transition': 'slow_process', 'requirements': ['slow_work']}]
        }
        
        # Very short timeout
        result = await framework.execute_workflow(workflow_spec, timeout_seconds=0.001)
        
        # Should either complete quickly or timeout
        assert result.outcome in [WorkflowOutcome.SUCCESS, WorkflowOutcome.TIMEOUT]


class TestBenchmarkSuite:
    @pytest.mark.asyncio
    async def test_benchmark_suite_creation(self):
        """Test creating and configuring benchmark suite."""
        suite = BenchmarkSuite()
        
        assert 'Obvian' in suite.frameworks
        assert 'LangGraph' in suite.frameworks
        assert 'CrewAI' in suite.frameworks
    
    @pytest.mark.asyncio
    async def test_single_workflow_benchmark(self):
        """Test running benchmark on a single workflow."""
        suite = BenchmarkSuite()
        
        simple_workflow = {
            'name': 'benchmark_test',
            'places': [
                {'name': 'input', 'tokens': 1},
                {'name': 'output'}
            ],
            'transitions': [
                {'name': 'transform', 'inputs': ['input'], 'outputs': ['output']}
            ],
            'agents': [
                {'name': 'transformer', 'capabilities': ['transform_data']}
            ],
            'tasks': [
                {'name': 'transform_task', 'transition': 'transform', 'requirements': ['transform_data']}
            ],
            'terminal_places': ['output']
        }
        
        # Run with small iteration count for test speed
        results = await suite.run_benchmark([simple_workflow], iterations=5, timeout_seconds=2)
        
        # Should have results for all frameworks
        assert 'Obvian' in results
        assert 'LangGraph' in results
        assert 'CrewAI' in results
        
        # Each framework should have results for the test workflow
        for framework_name, framework_results in results.items():
            assert 'benchmark_test' in framework_results
            benchmark_result = framework_results['benchmark_test']
            
            assert isinstance(benchmark_result, BenchmarkResult)
            assert benchmark_result.total_executions == 5
            assert benchmark_result.successful_executions >= 0
            assert benchmark_result.failed_executions >= 0
            assert benchmark_result.success_rate >= 0.0
            assert benchmark_result.success_rate <= 1.0
    
    def test_result_aggregation(self):
        """Test aggregation of execution results."""
        suite = BenchmarkSuite()
        
        # Create mock execution results
        execution_results = [
            ExecutionResult(WorkflowOutcome.SUCCESS, 100, 5),
            ExecutionResult(WorkflowOutcome.SUCCESS, 150, 5),
            ExecutionResult(WorkflowOutcome.DEADLOCK, 200, 3, error_message="Deadlocked"),
            ExecutionResult(WorkflowOutcome.SUCCESS, 120, 5),
            ExecutionResult(WorkflowOutcome.ERROR, 50, 1, error_message="Agent failed")
        ]
        
        result = suite._aggregate_results("TestFramework", "test_workflow", execution_results)
        
        assert result.total_executions == 5
        assert result.successful_executions == 3
        assert result.failed_executions == 2
        assert result.success_rate == 0.6
        assert result.avg_execution_time_ms == (100 + 150 + 120) / 3  # Only successful executions
        assert WorkflowOutcome.SUCCESS in result.outcomes
        assert WorkflowOutcome.DEADLOCK in result.outcomes
        assert WorkflowOutcome.ERROR in result.outcomes


class TestBenchmarkWorkflows:
    def test_get_benchmark_workflows(self):
        """Test that benchmark workflow specifications are valid."""
        workflows = get_benchmark_workflows()
        
        assert len(workflows) > 0
        
        for workflow in workflows:
            # Check required fields
            assert 'name' in workflow
            assert 'places' in workflow
            assert 'transitions' in workflow
            assert 'agents' in workflow
            assert 'tasks' in workflow
            
            # Check that places have required structure
            for place in workflow['places']:
                assert 'name' in place
            
            # Check that transitions reference valid places
            place_names = {place['name'] for place in workflow['places']}
            for transition in workflow['transitions']:
                assert 'name' in transition
                assert 'inputs' in transition
                assert 'outputs' in transition
                
                for input_place in transition['inputs']:
                    assert input_place in place_names, f"Input place {input_place} not found in places"
                
                for output_place in transition['outputs']:
                    assert output_place in place_names, f"Output place {output_place} not found in places"
            
            # Check that agents have capabilities
            for agent in workflow['agents']:
                assert 'name' in agent
                assert 'capabilities' in agent
                assert len(agent['capabilities']) > 0
            
            # Check that tasks reference valid transitions and requirements
            transition_names = {trans['name'] for trans in workflow['transitions']}
            all_capabilities = set()
            for agent in workflow['agents']:
                all_capabilities.update(agent['capabilities'])
            
            for task in workflow['tasks']:
                assert 'name' in task
                assert 'transition' in task
                assert 'requirements' in task
                
                assert task['transition'] in transition_names, f"Task transition {task['transition']} not found"
                
                for req in task['requirements']:
                    assert req in all_capabilities, f"Task requirement {req} not available in any agent"


class TestExecutionResult:
    def test_execution_result_creation(self):
        """Test creating execution results."""
        result = ExecutionResult(
            outcome=WorkflowOutcome.SUCCESS,
            execution_time_ms=123.45,
            steps_completed=8,
            final_marking={'place1': 0, 'place2': 1}
        )
        
        assert result.outcome == WorkflowOutcome.SUCCESS
        assert result.execution_time_ms == 123.45
        assert result.steps_completed == 8
        assert result.error_message is None
        assert result.final_marking == {'place1': 0, 'place2': 1}
    
    def test_execution_result_with_error(self):
        """Test creating execution results with errors."""
        result = ExecutionResult(
            outcome=WorkflowOutcome.ERROR,
            execution_time_ms=50.0,
            steps_completed=2,
            error_message="Something went wrong"
        )
        
        assert result.outcome == WorkflowOutcome.ERROR
        assert result.error_message == "Something went wrong"


class TestWorkflowOutcome:
    def test_workflow_outcomes_exist(self):
        """Test that all expected workflow outcomes are defined."""
        expected_outcomes = ['SUCCESS', 'DEADLOCK', 'TIMEOUT', 'ERROR', 'INCOMPLETE']
        
        for outcome_name in expected_outcomes:
            assert hasattr(WorkflowOutcome, outcome_name)
        
        # Test that outcomes have proper string values
        assert WorkflowOutcome.SUCCESS.value == "success"
        assert WorkflowOutcome.DEADLOCK.value == "deadlock"
        assert WorkflowOutcome.TIMEOUT.value == "timeout"
        assert WorkflowOutcome.ERROR.value == "error"
        assert WorkflowOutcome.INCOMPLETE.value == "incomplete"