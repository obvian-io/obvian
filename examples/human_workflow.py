#!/usr/bin/env python3
"""
Example demonstrating human-in-the-loop workflows with Obvian.

This example shows how to:
1. Create workflows requiring human decisions
2. Handle human notifications and responses
3. Manage timeouts and escalation
"""

import asyncio
import time
from obvian import (
    PetriNet, Agent, Task, WorkflowEngine,
    HumanPlace, HumanTransition, HumanGateway, 
    setup_default_gateway
)


async def main():
    print("👥 OBVIAN HUMAN-IN-THE-LOOP EXAMPLE")
    print("=" * 50)
    
    # Set up human gateway with logging notifications
    gateway = setup_default_gateway()
    
    print("\n📋 Creating expense approval workflow...")
    
    # Build expense approval workflow
    net = create_expense_approval_workflow()
    
    # Create agents
    agents = [
        create_expense_agent(),
        create_notification_agent()
    ]
    
    # Create workflow engine
    engine = WorkflowEngine(net)
    for agent in agents:
        engine.add_agent(agent)
    
    # Add tasks
    expense_task = Task(
        name="process_expense",
        requirements={"expense_processing"},
        payload={"amount": 2500, "category": "travel", "employee": "Alice"}
    )
    
    notify_task = Task(
        name="notify_submitter", 
        requirements={"notification"},
        payload={"message": "Your expense has been processed"}
    )
    
    engine.add_task("submit_expense", expense_task)
    engine.add_task("notify_decision", notify_task)
    
    print(f"Initial marking: {net.marking()}")
    
    # Start workflow execution
    print("\n🚀 Starting workflow...")
    
    # Execute first step (submit expense)
    if engine.step():
        print(f"After submission: {net.marking()}")
        
        # Now we should have a human task pending
        pending_tasks = gateway.get_pending_tasks()
        print(f"\n⏳ Pending human tasks: {len(pending_tasks)}")
        
        if pending_tasks:
            task = pending_tasks[0]
            print(f"   Task ID: {task.id}")
            print(f"   Assigned to: {task.assigned_to}")
            print(f"   Options: {task.options}")
            
            # Simulate human response after a delay
            print("\n⏱️  Waiting 2 seconds for 'human' to respond...")
            await asyncio.sleep(2)
            
            # Simulate manager approval
            print("✅ Manager approves expense")
            success = gateway.respond(task.id, "approve", user_id="manager123")
            print(f"   Response recorded: {success}")
            
            # Continue workflow execution
            print("\n🔄 Continuing workflow...")
            steps = 0
            while engine.step() and steps < 10:
                steps += 1
                print(f"   Step {steps}: {net.marking()}")
                
                # Check if we need more human input
                pending = gateway.get_pending_tasks()
                if pending:
                    print("   More human input required, breaking...")
                    break
            
            print(f"\nFinal marking: {net.marking()}")
    
    # Example 2: Rejection scenario
    print("\n" + "="*50)
    print("📋 Example 2: Rejection scenario")
    await run_rejection_scenario()
    
    # Example 3: Timeout handling
    print("\n" + "="*50)
    print("📋 Example 3: Timeout handling") 
    await run_timeout_scenario()


def create_expense_approval_workflow():
    """Create an expense approval workflow with human decisions."""
    net = PetriNet("expense_approval")
    
    # Regular places
    net.add_place("expense_submitted", tokens=1)
    net.add_place("processing_complete")
    net.add_place("approved")
    net.add_place("rejected")
    net.add_place("notification_sent")
    
    # Human approval place
    approval_place = HumanPlace(
        name="pending_approval",
        prompt="Expense approval required: ${amount} for {category} by {employee}",
        options=["approve", "reject"],
        timeout_seconds=30,  # Short timeout for demo
        assigned_to="manager"
    )
    net.places["pending_approval"] = approval_place
    
    # Transitions
    net.add_transition("submit_expense", 
                      inputs=["expense_submitted"], 
                      outputs=["pending_approval"])
    
    # Human response transitions
    approve_transition = HumanTransition(
        name="approve_expense",
        human_place=approval_place,
        response_value="approve",
        input_places=[approval_place],
        output_places=[net.places["approved"]]
    )
    
    reject_transition = HumanTransition(
        name="reject_expense",
        human_place=approval_place, 
        response_value="reject",
        input_places=[approval_place],
        output_places=[net.places["rejected"]]
    )
    
    net.transitions["approve_expense"] = approve_transition
    net.transitions["reject_expense"] = reject_transition
    
    # Notification step
    net.add_transition("notify_decision",
                      inputs=["approved", "processing_complete"],
                      outputs=["notification_sent"])
    
    net.add_transition("mark_processing_complete", 
                      inputs=["approved"],
                      outputs=["processing_complete"])
    
    return net


def create_expense_agent():
    """Create an agent that processes expenses."""
    agent = Agent("expense_processor", capabilities={"expense_processing"})
    
    def process_expense(task):
        print(f"💰 Processing expense: ${task.payload['amount']} for {task.payload['category']}")
        time.sleep(0.1)  # Simulate processing
        return {"status": "processed", "timestamp": time.time()}
    
    agent.register("expense_processing", process_expense)
    return agent


def create_notification_agent():
    """Create an agent that sends notifications."""
    agent = Agent("notifier", capabilities={"notification"})
    
    def send_notification(task):
        print(f"📧 Sending notification: {task.payload['message']}")
        time.sleep(0.1)
        return {"sent": True}
    
    agent.register("notification", send_notification)
    return agent


async def run_rejection_scenario():
    """Demonstrate expense rejection workflow."""
    print("Creating fresh workflow for rejection test...")
    
    # Reset gateway for clean slate  
    HumanGateway.reset()
    gateway = setup_default_gateway()
    
    # Create simple approval workflow
    net = PetriNet("rejection_test")
    net.add_place("submitted", tokens=1)
    
    approval_place = HumanPlace(
        name="pending_approval",
        prompt="Approve this large expense: $5000 for entertainment",
        options=["approve", "reject"], 
        timeout_seconds=60,
        assigned_to="finance_manager"
    )
    net.places["pending_approval"] = approval_place
    net.add_place("approved")
    net.add_place("rejected")
    
    net.add_transition("submit", inputs=["submitted"], outputs=["pending_approval"])
    
    # Human transitions
    approve_trans = HumanTransition("approve", approval_place, "approve",
                                   input_places=[approval_place], output_places=[net.places["approved"]])
    reject_trans = HumanTransition("reject", approval_place, "reject",
                                  input_places=[approval_place], output_places=[net.places["rejected"]])
    
    net.transitions["approve"] = approve_trans
    net.transitions["reject"] = reject_trans
    
    # Execute workflow
    engine = WorkflowEngine(net)
    engine.step()  # Submit
    
    pending = gateway.get_pending_tasks()
    if pending:
        task = pending[0]
        print(f"❌ Finance manager rejects expense")
        gateway.respond(task.id, "reject", "finance_manager")
        
        # Continue execution
        engine.step()  # Should fire rejection transition
        print(f"Final state: {net.marking()}")


async def run_timeout_scenario():
    """Demonstrate timeout and escalation."""
    print("Creating workflow with short timeout...")
    
    HumanGateway.reset()
    gateway = setup_default_gateway()
    
    # Create workflow with very short timeout
    net = PetriNet("timeout_test")
    net.add_place("submitted", tokens=1)
    
    timeout_place = HumanPlace(
        name="pending_urgent",
        prompt="URGENT: Security incident requires immediate response",
        options=["acknowledge", "escalate"],
        timeout_seconds=1,  # Very short for demo
        assigned_to="security_team"
    )
    net.places["pending_urgent"] = timeout_place
    net.add_place("acknowledged")
    net.add_place("escalated")
    
    net.add_transition("submit", inputs=["submitted"], outputs=["pending_urgent"])
    
    ack_trans = HumanTransition("acknowledge", timeout_place, "acknowledge",
                               input_places=[timeout_place], output_places=[net.places["acknowledged"]])
    net.transitions["acknowledge"] = ack_trans
    
    # Start workflow
    engine = WorkflowEngine(net)
    engine.step()
    
    print("⏰ Waiting for timeout...")
    await asyncio.sleep(2)  # Wait longer than timeout
    
    # Check for expired tasks
    expired = gateway.check_timeouts()
    print(f"💥 Expired tasks: {len(expired)}")
    
    if expired:
        task = expired[0]
        print(f"   Task {task.id} timed out after {task.timeout_seconds}s")
        print(f"   Status: {task.status}")
        
        # In a real system, this would trigger escalation workflows
        print("🚨 Triggering escalation workflow...")


if __name__ == "__main__":
    asyncio.run(main())