#!/usr/bin/env python3
"""
Example demonstrating Obvian's benchmark capabilities.

This example shows how to:
1. Run comparative benchmarks against other frameworks
2. Measure reliability improvements
3. Generate evaluation reports
"""

import asyncio
from obvian.evaluation import run_standard_benchmark, print_benchmark_results


async def main():
    print("📊 OBVIAN BENCHMARK EXAMPLE")
    print("=" * 50)
    
    print("Running comparative benchmark...")
    print("• Obvian vs LangGraph vs CrewAI")
    print("• 3 workflow types × 100 iterations each")
    print("• Measuring: reliability, latency, failure modes")
    print("\n⏱️  This may take a few minutes...")
    
    # Run benchmark with fewer iterations for demo
    results = await run_standard_benchmark(iterations=100)
    
    # Print formatted results
    print_benchmark_results(results)
    
    # Additional analysis
    print("\n📈 DETAILED ANALYSIS")
    print("=" * 50)
    
    # Calculate specific metrics for paper claims
    obvian_results = results.get('Obvian', {})
    langgraph_results = results.get('LangGraph', {})
    
    if obvian_results and langgraph_results:
        print("\n🔍 Reliability Analysis:")
        
        for workflow_name in obvian_results.keys():
            if workflow_name in langgraph_results:
                obvian_success = obvian_results[workflow_name].success_rate
                langgraph_success = langgraph_results[workflow_name].success_rate
                
                improvement = (obvian_success - langgraph_success) / langgraph_success * 100
                
                print(f"\n{workflow_name.replace('_', ' ').title()}:")
                print(f"  • Obvian: {obvian_success:.1%} success rate")
                print(f"  • LangGraph: {langgraph_success:.1%} success rate")
                print(f"  • Improvement: {improvement:.1f}%")
                
                # Show failure breakdown
                obvian_failures = obvian_results[workflow_name].outcomes
                langgraph_failures = langgraph_results[workflow_name].outcomes
                
                print(f"  • Obvian failures: {dict(obvian_failures)}")
                print(f"  • LangGraph failures: {dict(langgraph_failures)}")
    
    print("\n🎯 KEY INSIGHTS")
    print("=" * 50)
    print("• Obvian's formal verification prevents most deadlocks")
    print("• Petri net semantics provide cleaner concurrency handling") 
    print("• Explicit state management reduces race conditions")
    print("• Mathematical guarantees improve reliability")
    
    # Demonstrate specific failure modes
    await demonstrate_failure_modes()


async def demonstrate_failure_modes():
    """Show specific failure modes that Obvian prevents."""
    print("\n🚨 FAILURE MODE ANALYSIS")
    print("=" * 50)
    
    print("Common failure modes in other frameworks:")
    print("1. 🔒 DEADLOCKS: Agents waiting for resources that will never be available")
    print("2. 🌀 RACE CONDITIONS: Concurrent access to shared state")
    print("3. 🗑️  LOST STATE: Context lost during complex workflows")
    print("4. ⏰ TIMEOUT MISCONFIGURATIONS: Poor handling of long-running processes")
    print("5. 🔄 INFINITE LOOPS: Workflows that never terminate")
    
    print("\nHow Obvian prevents these:")
    print("✅ Deadlock detection through reachability analysis")
    print("✅ Explicit token-based state management")
    print("✅ Persistent markings with recovery")
    print("✅ Formal timeout modeling in Petri net structure")
    print("✅ Liveness verification ensures termination")
    
    # Example: Show a workflow that would deadlock in other frameworks
    from obvian import PetriNet, verify_workflow
    
    print("\n🔬 Example: Detecting resource deadlock")
    
    net = PetriNet("resource_contention")
    
    # Two processes competing for two resources
    net.add_place("process_a", tokens=1)
    net.add_place("process_b", tokens=1) 
    net.add_place("resource_1", tokens=1)
    net.add_place("resource_2", tokens=1)
    net.add_place("deadlocked")
    
    # Process A gets resource 1 first
    net.add_transition("a_get_r1", inputs=["process_a", "resource_1"], outputs=["a_has_r1"])
    net.add_place("a_has_r1")
    
    # Process B gets resource 2 first  
    net.add_transition("b_get_r2", inputs=["process_b", "resource_2"], outputs=["b_has_r2"])
    net.add_place("b_has_r2")
    
    # Now they both need the other resource (deadlock!)
    net.add_transition("a_get_r2", inputs=["a_has_r1", "resource_2"], outputs=["a_done"])
    net.add_transition("b_get_r1", inputs=["b_has_r2", "resource_1"], outputs=["b_done"])
    net.add_place("a_done")
    net.add_place("b_done")
    
    # Verify this workflow
    result = verify_workflow(net)
    
    print(f"Verification result: Deadlock-free = {result.is_deadlock_free}")
    if result.deadlock_states:
        print("Deadlock detected! States where workflow gets stuck:")
        for i, deadlock in enumerate(result.deadlock_states[:2]):
            print(f"  Deadlock {i+1}: {deadlock.to_dict(['process_a', 'process_b', 'resource_1', 'resource_2', 'a_has_r1', 'b_has_r2'])}")
    
    print("\n💡 In other frameworks, this would:")
    print("   • Run indefinitely waiting for resources")
    print("   • Eventually timeout with unclear error")
    print("   • Require extensive testing to discover")
    print("\n💡 With Obvian:")
    print("   • Detected before deployment")
    print("   • Clear explanation of deadlock state")
    print("   • Can redesign workflow to avoid issue")


if __name__ == "__main__":
    asyncio.run(main())