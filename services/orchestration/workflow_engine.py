#!/usr/bin/env python3
"""
Workflow Engine for AURA System
Provides workflow orchestration, task scheduling, and dependency management
"""

import asyncio
import logging
import time
import uuid
from typing import Dict, List, Any, Optional, Callable, Set
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
import threading
from concurrent.futures import ThreadPoolExecutor
import json

logger = logging.getLogger(__name__)

class TaskType(Enum):
    """Types of workflow tasks."""
    SEQUENTIAL = "sequential"
    PARALLEL = "parallel"
    CONDITIONAL = "conditional"
    LOOP = "loop"
    CUSTOM = "custom"

class TaskStatus(Enum):
    """Task execution status."""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    SKIPPED = "skipped"

class WorkflowStatus(Enum):
    """Workflow execution status."""
    CREATED = "created"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    PAUSED = "paused"

@dataclass
class Task:
    """Individual workflow task."""
    id: str
    name: str
    task_type: TaskType
    handler: Callable
    dependencies: List[str] = field(default_factory=list)
    parameters: Dict[str, Any] = field(default_factory=dict)
    timeout: Optional[float] = None
    retry_count: int = 0
    max_retries: int = 3
    status: TaskStatus = TaskStatus.PENDING
    result: Any = None
    error: Optional[str] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

@dataclass
class Workflow:
    """Workflow definition and execution state."""
    id: str
    name: str
    description: str
    tasks: Dict[str, Task] = field(default_factory=dict)
    status: WorkflowStatus = WorkflowStatus.CREATED
    created_at: datetime = field(default_factory=datetime.now)
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    context: Dict[str, Any] = field(default_factory=dict)
    metadata: Dict[str, Any] = field(default_factory=dict)
    error: Optional[str] = None

@dataclass
class WorkflowExecution:
    """Workflow execution tracking."""
    workflow_id: str
    execution_id: str
    status: WorkflowStatus
    started_at: datetime
    completed_at: Optional[datetime] = None
    task_results: Dict[str, Any] = field(default_factory=dict)
    execution_log: List[Dict[str, Any]] = field(default_factory=list)

class WorkflowEngine:
    """Workflow orchestration and execution engine."""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.workflows: Dict[str, Workflow] = {}
        self.executions: Dict[str, WorkflowExecution] = {}
        self.running = False
        
        # Configuration
        self.max_workers = config.get('max_workers', 10)
        self.default_timeout = config.get('default_timeout', 300)  # 5 minutes
        self.cleanup_interval = config.get('cleanup_interval', 3600)  # 1 hour
        self.execution_retention_days = config.get('execution_retention_days', 30)
        
        # Threading and execution
        self.executor = ThreadPoolExecutor(max_workers=self.max_workers)
        self.lock = threading.RLock()
        self.execution_tasks: Dict[str, asyncio.Task] = {}
        
        # Background tasks
        self.cleanup_task = None
        
        # Event handlers
        self.event_handlers: Dict[str, List[Callable]] = {
            'workflow_started': [],
            'workflow_completed': [],
            'workflow_failed': [],
            'task_started': [],
            'task_completed': [],
            'task_failed': []
        }
        
        logger.info("Workflow engine initialized")
    
    async def start(self):
        """Start the workflow engine."""
        if self.running:
            logger.warning("Workflow engine is already running")
            return
        
        self.running = True
        logger.info("Starting workflow engine")
        
        # Start cleanup task
        self.cleanup_task = asyncio.create_task(self._cleanup_loop())
        
        logger.info("Workflow engine started")
    
    async def stop(self):
        """Stop the workflow engine."""
        if not self.running:
            return
        
        self.running = False
        logger.info("Stopping workflow engine")
        
        # Cancel all running executions
        for execution_id, task in self.execution_tasks.items():
            task.cancel()
            logger.info(f"Cancelled workflow execution: {execution_id}")
        
        # Wait for tasks to complete
        if self.execution_tasks:
            await asyncio.gather(*self.execution_tasks.values(), return_exceptions=True)
        
        # Cancel cleanup task
        if self.cleanup_task:
            self.cleanup_task.cancel()
            try:
                await self.cleanup_task
            except asyncio.CancelledError:
                pass
        
        # Shutdown executor
        self.executor.shutdown(wait=True)
        
        logger.info("Workflow engine stopped")
    
    def create_workflow(self, name: str, description: str = "") -> str:
        """Create a new workflow."""
        workflow_id = str(uuid.uuid4())
        
        workflow = Workflow(
            id=workflow_id,
            name=name,
            description=description
        )
        
        with self.lock:
            self.workflows[workflow_id] = workflow
        
        logger.info(f"Created workflow: {name} ({workflow_id})")
        return workflow_id
    
    def add_task(self, workflow_id: str, task_name: str, task_type: TaskType,
                handler: Callable, dependencies: List[str] = None,
                parameters: Dict[str, Any] = None, timeout: Optional[float] = None,
                max_retries: int = 3) -> str:
        """Add a task to a workflow."""
        if workflow_id not in self.workflows:
            raise ValueError(f"Workflow not found: {workflow_id}")
        
        task_id = str(uuid.uuid4())
        
        task = Task(
            id=task_id,
            name=task_name,
            task_type=task_type,
            handler=handler,
            dependencies=dependencies or [],
            parameters=parameters or {},
            timeout=timeout or self.default_timeout,
            max_retries=max_retries
        )
        
        with self.lock:
            self.workflows[workflow_id].tasks[task_id] = task
        
        logger.info(f"Added task '{task_name}' to workflow {workflow_id}")
        return task_id
    
    async def execute_workflow(self, workflow_id: str, context: Dict[str, Any] = None) -> str:
        """Execute a workflow."""
        if workflow_id not in self.workflows:
            raise ValueError(f"Workflow not found: {workflow_id}")
        
        execution_id = str(uuid.uuid4())
        workflow = self.workflows[workflow_id]
        
        # Create execution tracking
        execution = WorkflowExecution(
            workflow_id=workflow_id,
            execution_id=execution_id,
            status=WorkflowStatus.RUNNING,
            started_at=datetime.now()
        )
        
        with self.lock:
            self.executions[execution_id] = execution
            workflow.status = WorkflowStatus.RUNNING
            workflow.started_at = datetime.now()
            workflow.context.update(context or {})
        
        # Start execution task
        execution_task = asyncio.create_task(
            self._execute_workflow_async(workflow, execution)
        )
        self.execution_tasks[execution_id] = execution_task
        
        # Trigger event
        await self._trigger_event('workflow_started', {
            'workflow_id': workflow_id,
            'execution_id': execution_id,
            'workflow': workflow
        })
        
        logger.info(f"Started workflow execution: {workflow.name} ({execution_id})")
        return execution_id
    
    async def _execute_workflow_async(self, workflow: Workflow, execution: WorkflowExecution):
        """Execute workflow asynchronously."""
        try:
            await self._execute_workflow_tasks(workflow, execution)
            await self._complete_workflow_successfully(workflow, execution)
            
        except Exception as e:
            await self._handle_workflow_failure(workflow, execution, e)
        
        finally:
            await self._cleanup_workflow_execution(execution)
    
    async def _execute_workflow_tasks(self, workflow: Workflow, execution: WorkflowExecution):
        """Execute all workflow tasks in dependency order."""
        task_graph = self._build_task_graph(workflow.tasks)
        completed_tasks = set()
        
        while len(completed_tasks) < len(workflow.tasks):
            ready_tasks = self._find_ready_tasks(workflow.tasks, completed_tasks)
            
            if not ready_tasks:
                await self._handle_no_ready_tasks(workflow.tasks)
            
            await self._execute_ready_tasks(ready_tasks, workflow, execution, completed_tasks)
    
    def _find_ready_tasks(self, tasks: Dict[str, Task], completed_tasks: set) -> List[Task]:
        """Find tasks that are ready to execute."""
        ready_tasks = []
        for task_id, task in tasks.items():
            if (task_id not in completed_tasks and 
                task.status == TaskStatus.PENDING and
                all(dep in completed_tasks for dep in task.dependencies)):
                ready_tasks.append(task)
        return ready_tasks
    
    async def _handle_no_ready_tasks(self, tasks: Dict[str, Task]):
        """Handle case when no tasks are ready to execute."""
        failed_tasks = [t for t in tasks.values() if t.status == TaskStatus.FAILED]
        if failed_tasks:
            raise Exception(f"Workflow failed due to failed tasks: {[t.name for t in failed_tasks]}")
        else:
            raise Exception("Circular dependency detected or no tasks ready to execute")
    
    async def _execute_ready_tasks(self, ready_tasks: List[Task], workflow: Workflow, 
                                 execution: WorkflowExecution, completed_tasks: set):
        """Execute ready tasks either sequentially or in parallel."""
        if self._should_execute_sequentially(ready_tasks):
            await self._execute_tasks_sequentially(ready_tasks, workflow, execution, completed_tasks)
        else:
            await self._execute_tasks_in_parallel(ready_tasks, workflow, execution, completed_tasks)
    
    def _should_execute_sequentially(self, ready_tasks: List[Task]) -> bool:
        """Determine if tasks should be executed sequentially."""
        return len(ready_tasks) == 1 or all(t.task_type != TaskType.PARALLEL for t in ready_tasks)
    
    async def _execute_tasks_sequentially(self, ready_tasks: List[Task], workflow: Workflow,
                                        execution: WorkflowExecution, completed_tasks: set):
        """Execute tasks sequentially with retry logic."""
        for task in ready_tasks:
            await self._execute_task(task, workflow, execution)
            
            if task.status == TaskStatus.COMPLETED:
                completed_tasks.add(task.id)
            elif task.status == TaskStatus.FAILED:
                if await self._should_retry_task(task):
                    await self._retry_task(task)
                else:
                    raise Exception(f"Task failed: {task.name} - {task.error}")
    
    async def _execute_tasks_in_parallel(self, ready_tasks: List[Task], workflow: Workflow,
                                       execution: WorkflowExecution, completed_tasks: set):
        """Execute tasks in parallel."""
        parallel_tasks = [self._execute_task(task, workflow, execution) for task in ready_tasks]
        await asyncio.gather(*parallel_tasks)
        
        for task in ready_tasks:
            if task.status == TaskStatus.COMPLETED:
                completed_tasks.add(task.id)
            elif task.status == TaskStatus.FAILED:
                raise Exception(f"Task failed: {task.name} - {task.error}")
    
    async def _should_retry_task(self, task: Task) -> bool:
        """Check if task should be retried."""
        return task.max_retries > 0 and task.retry_count < task.max_retries
    
    async def _retry_task(self, task: Task):
        """Retry a failed task."""
        task.retry_count += 1
        task.status = TaskStatus.PENDING
        logger.info(f"Retrying task {task.name} (attempt {task.retry_count + 1})")
    
    async def _complete_workflow_successfully(self, workflow: Workflow, execution: WorkflowExecution):
        """Mark workflow as completed and trigger events."""
        workflow.status = WorkflowStatus.COMPLETED
        workflow.completed_at = datetime.now()
        execution.status = WorkflowStatus.COMPLETED
        execution.completed_at = datetime.now()
        
        await self._trigger_event('workflow_completed', {
            'workflow_id': workflow.id,
            'execution_id': execution.execution_id,
            'workflow': workflow
        })
        
        logger.info(f"Workflow completed: {workflow.name} ({execution.execution_id})")
    
    async def _handle_workflow_failure(self, workflow: Workflow, execution: WorkflowExecution, error: Exception):
        """Handle workflow failure."""
        workflow.status = WorkflowStatus.FAILED
        workflow.error = str(error)
        workflow.completed_at = datetime.now()
        execution.status = WorkflowStatus.FAILED
        execution.completed_at = datetime.now()
        
        await self._trigger_event('workflow_failed', {
            'workflow_id': workflow.id,
            'execution_id': execution.execution_id,
            'workflow': workflow,
            'error': str(error)
        })
        
        logger.error(f"Workflow failed: {workflow.name} ({execution.execution_id}) - {error}")
    
    async def _cleanup_workflow_execution(self, execution: WorkflowExecution):
        """Clean up workflow execution resources."""
        if execution.execution_id in self.execution_tasks:
            del self.execution_tasks[execution.execution_id]
    
    async def _execute_task(self, task: Task, workflow: Workflow, execution: WorkflowExecution):
        """Execute a single task."""
        task.status = TaskStatus.RUNNING
        task.started_at = datetime.now()
        
        # Log task start
        execution.execution_log.append({
            'timestamp': datetime.now().isoformat(),
            'event': 'task_started',
            'task_id': task.id,
            'task_name': task.name
        })
        
        # Trigger task started event
        await self._trigger_event('task_started', {
            'workflow_id': workflow.id,
            'execution_id': execution.execution_id,
            'task': task
        })
        
        try:
            # Prepare task context
            task_context = {
                'workflow_context': workflow.context,
                'task_parameters': task.parameters,
                'execution_results': execution.task_results
            }
            
            # Execute task with timeout
            if asyncio.iscoroutinefunction(task.handler):
                if task.timeout:
                    task.result = await asyncio.wait_for(
                        task.handler(task_context), timeout=task.timeout
                    )
                else:
                    task.result = await task.handler(task_context)
            else:
                # Run synchronous handler in executor
                if task.timeout:
                    task.result = await asyncio.wait_for(
                        asyncio.get_event_loop().run_in_executor(
                            self.executor, task.handler, task_context
                        ), timeout=task.timeout
                    )
                else:
                    task.result = await asyncio.get_event_loop().run_in_executor(
                        self.executor, task.handler, task_context
                    )
            
            # Mark task as completed
            task.status = TaskStatus.COMPLETED
            task.completed_at = datetime.now()
            execution.task_results[task.id] = task.result
            
            # Log task completion
            execution.execution_log.append({
                'timestamp': datetime.now().isoformat(),
                'event': 'task_completed',
                'task_id': task.id,
                'task_name': task.name,
                'result': str(task.result)[:1000]  # Truncate large results
            })
            
            # Trigger task completed event
            await self._trigger_event('task_completed', {
                'workflow_id': workflow.id,
                'execution_id': execution.execution_id,
                'task': task
            })
            
            logger.info(f"Task completed: {task.name}")
            
        except asyncio.TimeoutError:
            task.status = TaskStatus.FAILED
            task.error = f"Task timed out after {task.timeout} seconds"
            task.completed_at = datetime.now()
            
            # Log task failure
            execution.execution_log.append({
                'timestamp': datetime.now().isoformat(),
                'event': 'task_failed',
                'task_id': task.id,
                'task_name': task.name,
                'error': task.error
            })
            
            # Trigger task failed event
            await self._trigger_event('task_failed', {
                'workflow_id': workflow.id,
                'execution_id': execution.execution_id,
                'task': task,
                'error': task.error
            })
            
            logger.error(f"Task timed out: {task.name}")
            
        except Exception as e:
            task.status = TaskStatus.FAILED
            task.error = str(e)
            task.completed_at = datetime.now()
            
            # Log task failure
            execution.execution_log.append({
                'timestamp': datetime.now().isoformat(),
                'event': 'task_failed',
                'task_id': task.id,
                'task_name': task.name,
                'error': task.error
            })
            
            # Trigger task failed event
            await self._trigger_event('task_failed', {
                'workflow_id': workflow.id,
                'execution_id': execution.execution_id,
                'task': task,
                'error': task.error
            })
            
            logger.error(f"Task failed: {task.name} - {e}")
    
    def _build_task_graph(self, tasks: Dict[str, Task]) -> Dict[str, List[str]]:
        """Build task dependency graph."""
        graph = {}
        for task_id, task in tasks.items():
            graph[task_id] = task.dependencies.copy()
        return graph
    
    async def cancel_workflow(self, execution_id: str) -> bool:
        """Cancel a running workflow execution."""
        if execution_id not in self.executions:
            return False
        
        if execution_id in self.execution_tasks:
            self.execution_tasks[execution_id].cancel()
            
            # Update status
            execution = self.executions[execution_id]
            execution.status = WorkflowStatus.CANCELLED
            execution.completed_at = datetime.now()
            
            if execution.workflow_id in self.workflows:
                workflow = self.workflows[execution.workflow_id]
                workflow.status = WorkflowStatus.CANCELLED
                workflow.completed_at = datetime.now()
            
            logger.info(f"Cancelled workflow execution: {execution_id}")
            return True
        
        return False
    
    async def get_workflow_status(self, workflow_id: str) -> Optional[Dict[str, Any]]:
        """Get workflow status and execution details."""
        if workflow_id not in self.workflows:
            return None
        
        workflow = self.workflows[workflow_id]
        
        # Get recent executions
        recent_executions = [
            {
                'execution_id': exec.execution_id,
                'status': exec.status.value,
                'started_at': exec.started_at.isoformat(),
                'completed_at': exec.completed_at.isoformat() if exec.completed_at else None
            }
            for exec in self.executions.values()
            if exec.workflow_id == workflow_id
        ]
        
        # Get task statuses
        task_statuses = {
            task_id: {
                'name': task.name,
                'status': task.status.value,
                'retry_count': task.retry_count,
                'error': task.error
            }
            for task_id, task in workflow.tasks.items()
        }
        
        return {
            'workflow_id': workflow.id,
            'name': workflow.name,
            'description': workflow.description,
            'status': workflow.status.value,
            'created_at': workflow.created_at.isoformat(),
            'started_at': workflow.started_at.isoformat() if workflow.started_at else None,
            'completed_at': workflow.completed_at.isoformat() if workflow.completed_at else None,
            'task_count': len(workflow.tasks),
            'task_statuses': task_statuses,
            'recent_executions': recent_executions[-10:],  # Last 10 executions
            'error': workflow.error
        }
    
    async def get_execution_details(self, execution_id: str) -> Optional[Dict[str, Any]]:
        """Get detailed execution information."""
        if execution_id not in self.executions:
            return None
        
        execution = self.executions[execution_id]
        
        return {
            'execution_id': execution.execution_id,
            'workflow_id': execution.workflow_id,
            'status': execution.status.value,
            'started_at': execution.started_at.isoformat(),
            'completed_at': execution.completed_at.isoformat() if execution.completed_at else None,
            'task_results': execution.task_results,
            'execution_log': execution.execution_log
        }
    
    def add_event_handler(self, event_type: str, handler: Callable):
        """Add event handler for workflow events."""
        if event_type in self.event_handlers:
            self.event_handlers[event_type].append(handler)
            logger.info(f"Added event handler for {event_type}")
    
    def remove_event_handler(self, event_type: str, handler: Callable):
        """Remove event handler."""
        if event_type in self.event_handlers and handler in self.event_handlers[event_type]:
            self.event_handlers[event_type].remove(handler)
            logger.info(f"Removed event handler for {event_type}")
    
    async def _trigger_event(self, event_type: str, event_data: Dict[str, Any]):
        """Trigger event handlers."""
        if event_type in self.event_handlers:
            for handler in self.event_handlers[event_type]:
                try:
                    if asyncio.iscoroutinefunction(handler):
                        await handler(event_data)
                    else:
                        handler(event_data)
                except Exception as e:
                    logger.error(f"Error in event handler for {event_type}: {e}")
    
    async def _cleanup_loop(self):
        """Background cleanup of old executions."""
        while self.running:
            try:
                await self._cleanup_old_executions()
                await asyncio.sleep(self.cleanup_interval)
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in cleanup loop: {e}")
                await asyncio.sleep(60)
    
    async def _cleanup_old_executions(self):
        """Remove old execution records."""
        cutoff_date = datetime.now() - timedelta(days=self.execution_retention_days)
        
        old_executions = []
        for execution_id, execution in self.executions.items():
            if execution.completed_at and execution.completed_at < cutoff_date:
                old_executions.append(execution_id)
        
        for execution_id in old_executions:
            del self.executions[execution_id]
        
        if old_executions:
            logger.info(f"Cleaned up {len(old_executions)} old workflow executions")
    
    async def list_workflows(self) -> List[Dict[str, Any]]:
        """List all workflows with basic information."""
        return [
            {
                'workflow_id': workflow.id,
                'name': workflow.name,
                'description': workflow.description,
                'status': workflow.status.value,
                'task_count': len(workflow.tasks),
                'created_at': workflow.created_at.isoformat()
            }
            for workflow in self.workflows.values()
        ]
    
    async def delete_workflow(self, workflow_id: str) -> bool:
        """Delete a workflow and its executions."""
        if workflow_id not in self.workflows:
            return False
        
        # Cancel any running executions
        running_executions = [
            exec_id for exec_id, exec in self.executions.items()
            if exec.workflow_id == workflow_id and exec.status == WorkflowStatus.RUNNING
        ]
        
        for exec_id in running_executions:
            await self.cancel_workflow(exec_id)
        
        # Remove workflow and its executions
        del self.workflows[workflow_id]
        
        executions_to_remove = [
            exec_id for exec_id, exec in self.executions.items()
            if exec.workflow_id == workflow_id
        ]
        
        for exec_id in executions_to_remove:
            del self.executions[exec_id]
        
        logger.info(f"Deleted workflow {workflow_id} and {len(executions_to_remove)} executions")
        return True