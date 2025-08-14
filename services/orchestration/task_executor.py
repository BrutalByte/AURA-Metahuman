#!/usr/bin/env python3
"""
Task Executor for Workflow Engine
Handles individual task execution logic
"""

import asyncio
import logging
import time
from typing import Dict, Any, Optional
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor

from .workflow_models import Task, TaskStatus, WorkflowExecution

logger = logging.getLogger(__name__)

class TaskExecutor:
    """Handles execution of individual workflow tasks."""
    
    def __init__(self, executor: ThreadPoolExecutor):
        self.executor = executor
    
    async def execute_task(self, task: Task, workflow_context: Dict[str, Any], 
                          execution: WorkflowExecution) -> None:
        """Execute a single task with proper error handling and logging."""
        task.status = TaskStatus.RUNNING
        task.started_at = datetime.now()
        
        # Log task start
        execution.execution_log.append({
            'timestamp': datetime.now().isoformat(),
            'event': 'task_started',
            'task_id': task.id,
            'task_name': task.name
        })
        
        try:
            # Prepare task context
            task_context = {
                'workflow_context': workflow_context,
                'task_parameters': task.parameters,
                'execution_results': execution.task_results
            }
            
            # Execute with timeout
            task.result = await self._execute_with_timeout(task, task_context)
            
            # Mark as completed
            task.status = TaskStatus.COMPLETED
            task.completed_at = datetime.now()
            execution.task_results[task.id] = task.result
            
            # Log completion
            execution.execution_log.append({
                'timestamp': datetime.now().isoformat(),
                'event': 'task_completed',
                'task_id': task.id,
                'task_name': task.name,
                'result': str(task.result)[:1000]  # Truncate large results
            })
            
            logger.info(f"Task completed: {task.name}")
            
        except asyncio.TimeoutError:
            await self._handle_task_timeout(task, execution)
        except Exception as e:
            await self._handle_task_error(task, execution, e)
    
    async def _execute_with_timeout(self, task: Task, context: Dict[str, Any]) -> Any:
        """Execute task handler with timeout."""
        if asyncio.iscoroutinefunction(task.handler):
            if task.timeout:
                return await asyncio.wait_for(task.handler(context), timeout=task.timeout)
            else:
                return await task.handler(context)
        else:
            # Run synchronous handler in executor
            if task.timeout:
                return await asyncio.wait_for(
                    asyncio.get_event_loop().run_in_executor(
                        self.executor, task.handler, context
                    ), timeout=task.timeout
                )
            else:
                return await asyncio.get_event_loop().run_in_executor(
                    self.executor, task.handler, context
                )
    
    async def _handle_task_timeout(self, task: Task, execution: WorkflowExecution):
        """Handle task timeout."""
        task.status = TaskStatus.FAILED
        task.error = f"Task timed out after {task.timeout} seconds"
        task.completed_at = datetime.now()
        
        execution.execution_log.append({
            'timestamp': datetime.now().isoformat(),
            'event': 'task_failed',
            'task_id': task.id,
            'task_name': task.name,
            'error': task.error
        })
        
        logger.error(f"Task timed out: {task.name}")
    
    async def _handle_task_error(self, task: Task, execution: WorkflowExecution, error: Exception):
        """Handle task execution error."""
        task.status = TaskStatus.FAILED
        task.error = str(error)
        task.completed_at = datetime.now()
        
        execution.execution_log.append({
            'timestamp': datetime.now().isoformat(),
            'event': 'task_failed',
            'task_id': task.id,
            'task_name': task.name,
            'error': task.error
        })
        
        logger.error(f"Task failed: {task.name} - {error}")