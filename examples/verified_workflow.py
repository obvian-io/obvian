#!/usr/bin/env python3
"""
Example demonstrating Obvian's formal verification capabilities.

This example shows how to:
1. Build a workflow with potential concurrency issues
2. Verify workflow properties before deployment  
3. Catch design problems through formal analysis
"""

from obvian import PetriNet, verify_workflow, check_invariant


def main():
    print("🔍 OBVIAN VERIFICATION EXAMPLE")
    print("=" * 50)
    
    # Example 1: Well-designed workflow
    print("\n📋 Example 1: Well-designed workflow")
    good_net = create_good_workflow()
    result = verify_workflow(good_net, max_markings=500)
    
    print(f"✅ Verification Results:")
    print(f"   Deadlock-free: {result.is_deadlock_free}")
    print(f"   Live: {result.is_live}")
    print(f"   Bounded: {result.is_bounded} (max tokens: {result.max_tokens})")
    print(f"   Reachable states: {result.reachable_markings}")
    print(f"   Verification time: {result.verification_time_ms:.1f}ms")
    
    if result.error_message:
        print(f"❌ Error: {result.error_message}")
    
    # Example 2: Problematic workflow with deadlock
    print("\n📋 Example 2: Problematic workflow (deadlock)")
    bad_net = create_deadlocking_workflow()
    result = verify_workflow(bad_net, max_markings=500)
    
    print(f"❌ Verification Results:")
    print(f"   Deadlock-free: {result.is_deadlock_free}")
    print(f"   Deadlock states found: {len(result.deadlock_states)}")
    
    if result.deadlock_states:
        print("   Deadlock example:", result.deadlock_states[0].to_dict(['waiting_a', 'waiting_b', 'resource_a', 'resource_b', 'done']))
    
    # Example 3: Custom invariant checking
    print("\n📋 Example 3: Custom invariant checking")
    bounded_net = create_bounded_workflow()
    
    # Check custom invariant: "At most 3 concurrent processes"
    def max_concurrent_invariant(marking):
        concurrent = marking.get('processing_1', 0) + marking.get('processing_2', 0) + marking.get('processing_3', 0)
        return concurrent <= 3
    
    invariant_holds = check_invariant(bounded_net, max_concurrent_invariant, max_markings=1000)
    print(f"   Invariant 'at most 3 concurrent': {invariant_holds}")
    
    # Check resource constraint: "Total resources never exceed capacity"
    def resource_constraint(marking):
        allocated = marking.get('resource_allocated', 0)
        return allocated <= 10
    
    resource_ok = check_invariant(bounded_net, resource_constraint, max_markings=1000)
    print(f"   Invariant 'resource limit': {resource_ok}")
    
    print("\n🎯 Key Benefits:")
    print("   • Catch deadlocks before deployment")
    print("   • Verify resource constraints")
    print("   • Ensure workflow completion guarantees")
    print("   • Mathematical proof of correctness")


def create_good_workflow():
    """Create a well-designed workflow without issues."""
    net = PetriNet("good_workflow")
    
    # Sequential pipeline - no concurrency issues
    net.add_place("start", tokens=1)
    net.add_place("step1")
    net.add_place("step2")
    net.add_place("finished")
    
    net.add_transition("do_step1", inputs=["start"], outputs=["step1"])
    net.add_transition("do_step2", inputs=["step1"], outputs=["step2"])
    net.add_transition("finish", inputs=["step2"], outputs=["finished"])
    
    # Mark terminal place
    net.places["finished"].metadata['terminal'] = True
    
    return net


def create_deadlocking_workflow():
    """Create a workflow that can deadlock due to resource contention."""
    net = PetriNet("deadlock_workflow")
    
    # Two processes that need both resources but acquire them in different orders
    net.add_place("waiting_a", tokens=1)  # Process A waiting
    net.add_place("waiting_b", tokens=1)  # Process B waiting
    net.add_place("resource_a", tokens=1)  # Resource A available
    net.add_place("resource_b", tokens=1)  # Resource B available
    net.add_place("done")
    
    # Process A: get resource_a first, then resource_b
    net.add_transition("a_get_resource_a", 
                      inputs=["waiting_a", "resource_a"],
                      outputs=["a_has_a"])
    net.add_place("a_has_a")
    
    net.add_transition("a_get_resource_b",
                      inputs=["a_has_a", "resource_b"], 
                      outputs=["a_has_both"])
    net.add_place("a_has_both")
    
    net.add_transition("a_finish",
                      inputs=["a_has_both"],
                      outputs=["done", "resource_a", "resource_b"])
    
    # Process B: get resource_b first, then resource_a (OPPOSITE ORDER!)
    net.add_transition("b_get_resource_b",
                      inputs=["waiting_b", "resource_b"],
                      outputs=["b_has_b"])
    net.add_place("b_has_b")
    
    net.add_transition("b_get_resource_a",
                      inputs=["b_has_b", "resource_a"],
                      outputs=["b_has_both"])
    net.add_place("b_has_both")
    
    net.add_transition("b_finish",
                      inputs=["b_has_both"],
                      outputs=["done", "resource_a", "resource_b"])
    
    # This can deadlock when A holds resource_a and B holds resource_b
    # and both are waiting for the other resource
    
    return net


def create_bounded_workflow():
    """Create a workflow for testing boundedness properties."""
    net = PetriNet("bounded_workflow")
    
    # Producer-consumer with bounded buffers
    net.add_place("items", tokens=5)
    net.add_place("processing_1")
    net.add_place("processing_2") 
    net.add_place("processing_3")
    net.add_place("resource_allocated")
    net.add_place("completed")
    
    # Processing transitions
    net.add_transition("start_process_1", inputs=["items"], outputs=["processing_1", "resource_allocated"])
    net.add_transition("start_process_2", inputs=["items"], outputs=["processing_2", "resource_allocated"])
    net.add_transition("start_process_3", inputs=["items"], outputs=["processing_3", "resource_allocated"])
    
    # Completion transitions
    net.add_transition("finish_process_1", inputs=["processing_1"], outputs=["completed"])
    net.add_transition("finish_process_2", inputs=["processing_2"], outputs=["completed"])  
    net.add_transition("finish_process_3", inputs=["processing_3"], outputs=["completed"])
    
    # Resource cleanup
    net.add_transition("cleanup_1", inputs=["completed", "resource_allocated"], outputs=[])
    net.add_transition("cleanup_2", inputs=["completed", "resource_allocated"], outputs=[])
    
    return net


if __name__ == "__main__":
    main()