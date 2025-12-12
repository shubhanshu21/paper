"""
Retry logic with exponential backoff and circuit breaker for Dhan API calls.
FIX #3: Implement reliable Dhan API calling with retries
"""

import time
import logging
from typing import Callable, Any, Optional, List
from datetime import datetime, timedelta
from enum import Enum

logger = logging.getLogger('broker.api')


class CircuitState(Enum):
    """States for the circuit breaker pattern"""
    CLOSED = "closed"          # All requests pass through
    OPEN = "open"              # All requests fail immediately
    HALF_OPEN = "half_open"    # Allow test requests


class CircuitBreaker:
    """
    Circuit breaker pattern implementation for Dhan API resilience.
    
    Tracks failures and temporarily prevents requests when threshold is exceeded.
    """
    
    def __init__(self, failure_threshold: int = 5, recovery_timeout: int = 60):
        """
        Initialize circuit breaker.
        
        Args:
            failure_threshold: Number of failures before opening circuit
            recovery_timeout: Seconds to wait before attempting recovery
        """
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.failure_count = 0
        self.last_failure_time = None
        self.state = CircuitState.CLOSED
    
    def record_success(self):
        """Record a successful request"""
        self.failure_count = 0
        if self.state == CircuitState.HALF_OPEN:
            self.state = CircuitState.CLOSED
            logger.info("Circuit breaker: CLOSED (recovery successful)")
    
    def record_failure(self):
        """Record a failed request"""
        self.failure_count += 1
        self.last_failure_time = datetime.utcnow()
        
        if self.failure_count >= self.failure_threshold:
            self.state = CircuitState.OPEN
            logger.warning(f"Circuit breaker: OPEN (failure threshold reached: {self.failure_count})")
    
    def can_execute(self) -> bool:
        """Check if a request can be executed"""
        if self.state == CircuitState.CLOSED:
            return True
        
        if self.state == CircuitState.OPEN:
            # Check if it's time to try recovery
            if self.last_failure_time:
                elapsed = (datetime.utcnow() - self.last_failure_time).total_seconds()
                if elapsed >= self.recovery_timeout:
                    self.state = CircuitState.HALF_OPEN
                    logger.info("Circuit breaker: HALF_OPEN (attempting recovery)")
                    return True
            return False
        
        # HALF_OPEN state - allow single test request
        return True
    
    def get_status(self) -> dict:
        """Get circuit breaker status for monitoring"""
        return {
            'state': self.state.value,
            'failure_count': self.failure_count,
            'last_failure_time': self.last_failure_time.isoformat() if self.last_failure_time else None,
            'recovery_timeout': self.recovery_timeout,
        }


class RetryConfig:
    """Configuration for retry behavior"""
    
    def __init__(
        self,
        max_attempts: int = 3,
        initial_delay: float = 1.0,
        max_delay: float = 32.0,
        backoff_multiplier: float = 2.0,
        jitter: bool = True,
        retryable_status_codes: Optional[List[int]] = None,
    ):
        """
        Initialize retry configuration.
        
        Args:
            max_attempts: Maximum number of retry attempts
            initial_delay: Initial retry delay in seconds
            max_delay: Maximum retry delay in seconds
            backoff_multiplier: Multiplier for exponential backoff
            jitter: Whether to add random jitter to delays
            retryable_status_codes: HTTP status codes that should trigger retry
        """
        self.max_attempts = max_attempts
        self.initial_delay = initial_delay
        self.max_delay = max_delay
        self.backoff_multiplier = backoff_multiplier
        self.jitter = jitter
        self.retryable_status_codes = retryable_status_codes or [408, 429, 500, 502, 503, 504]
    
    def calculate_delay(self, attempt: int) -> float:
        """
        Calculate delay for given attempt number using exponential backoff.
        
        Args:
            attempt: Attempt number (0-indexed)
            
        Returns:
            Delay in seconds
        """
        delay = self.initial_delay * (self.backoff_multiplier ** attempt)
        delay = min(delay, self.max_delay)
        
        if self.jitter:
            import random
            jitter_amount = delay * 0.1  # 10% jitter
            delay = delay + random.uniform(-jitter_amount, jitter_amount)
            delay = max(0.1, delay)  # Ensure delay is at least 100ms
        
        return delay


class DhanAPIRetry:
    """Wrapper for Dhan API calls with retry logic"""
    
    def __init__(self, circuit_breaker: Optional[CircuitBreaker] = None):
        """
        Initialize Dhan API retry wrapper.
        
        Args:
            circuit_breaker: Optional circuit breaker instance
        """
        self.circuit_breaker = circuit_breaker or CircuitBreaker()
        self.default_config = RetryConfig()
    
    def call(
        self,
        func: Callable,
        *args,
        config: Optional[RetryConfig] = None,
        timeout: int = 10,
        **kwargs
    ) -> Any:
        """
        Call a Dhan API function with retry logic.
        
        Args:
            func: Callable function (e.g., requests.get)
            *args: Positional arguments for func
            config: RetryConfig for this call (uses defaults if not provided)
            timeout: Request timeout in seconds
            **kwargs: Keyword arguments for func
            
        Returns:
            Response from func
            
        Raises:
            Exception: If all retry attempts fail
        """
        if not self.circuit_breaker.can_execute():
            raise RuntimeError("Circuit breaker is OPEN - API temporarily unavailable")
        
        config = config or self.default_config
        attempt = 0
        last_exception = None
        
        while attempt < config.max_attempts:
            try:
                logger.debug(f"Dhan API call (attempt {attempt + 1}/{config.max_attempts}): {func.__name__}")
                
                # Set timeout if supported by function (for requests library)
                if 'timeout' not in kwargs and timeout:
                    kwargs['timeout'] = timeout
                
                response = func(*args, **kwargs)
                
                # Check if response is successful
                if hasattr(response, 'status_code'):
                    if response.status_code < 400:
                        self.circuit_breaker.record_success()
                        return response
                    
                    # Check if status code is retryable
                    if response.status_code in config.retryable_status_codes:
                        logger.warning(
                            f"Dhan API returned retryable status {response.status_code}. "
                            f"Attempt {attempt + 1}/{config.max_attempts}"
                        )
                        last_exception = Exception(f"HTTP {response.status_code}")
                    else:
                        # Non-retryable error
                        self.circuit_breaker.record_failure()
                        response.raise_for_status()
                else:
                    # Non-HTTP response (success)
                    self.circuit_breaker.record_success()
                    return response
                
            except (ConnectionError, TimeoutError) as e:
                logger.warning(
                    f"Dhan API connection error (attempt {attempt + 1}/{config.max_attempts}): {e}"
                )
                last_exception = e
            
            except Exception as e:
                logger.error(f"Dhan API unexpected error: {e}")
                self.circuit_breaker.record_failure()
                raise
            
            # Calculate delay and sleep
            attempt += 1
            if attempt < config.max_attempts:
                delay = config.calculate_delay(attempt - 1)
                logger.info(f"Retrying in {delay:.2f} seconds...")
                time.sleep(delay)
        
        # All attempts exhausted
        self.circuit_breaker.record_failure()
        logger.error(
            f"Dhan API failed after {config.max_attempts} attempts. Last error: {last_exception}"
        )
        raise RuntimeError(
            f"Dhan API call failed after {config.max_attempts} retries: {last_exception}"
        )
    
    async def call_async(
        self,
        func: Callable,
        *args,
        config: Optional[RetryConfig] = None,
        timeout: int = 10,
        **kwargs
    ) -> Any:
        """
        Async version of call method for async functions.
        
        Args:
            func: Async callable function
            *args: Positional arguments for func
            config: RetryConfig for this call
            timeout: Request timeout in seconds
            **kwargs: Keyword arguments for func
            
        Returns:
            Response from func
            
        Raises:
            Exception: If all retry attempts fail
        """
        import asyncio
        
        if not self.circuit_breaker.can_execute():
            raise RuntimeError("Circuit breaker is OPEN - API temporarily unavailable")
        
        config = config or self.default_config
        attempt = 0
        last_exception = None
        
        while attempt < config.max_attempts:
            try:
                logger.debug(f"Dhan API async call (attempt {attempt + 1}/{config.max_attempts})")
                
                if 'timeout' not in kwargs and timeout:
                    kwargs['timeout'] = timeout
                
                response = await asyncio.wait_for(
                    func(*args, **kwargs),
                    timeout=timeout
                )
                
                if hasattr(response, 'status_code') and response.status_code < 400:
                    self.circuit_breaker.record_success()
                    return response
                
                self.circuit_breaker.record_success()
                return response
                
            except asyncio.TimeoutError:
                logger.warning(
                    f"Dhan API async timeout (attempt {attempt + 1}/{config.max_attempts})"
                )
                last_exception = asyncio.TimeoutError()
            
            except Exception as e:
                logger.error(f"Dhan API async error: {e}")
                last_exception = e
            
            # Calculate delay and sleep
            attempt += 1
            if attempt < config.max_attempts:
                delay = config.calculate_delay(attempt - 1)
                logger.info(f"Retrying async in {delay:.2f} seconds...")
                await asyncio.sleep(delay)
        
        # All attempts exhausted
        self.circuit_breaker.record_failure()
        logger.error(
            f"Dhan API async failed after {config.max_attempts} attempts. Last error: {last_exception}"
        )
        raise RuntimeError(
            f"Dhan API async call failed after {config.max_attempts} retries: {last_exception}"
        )


# Global instances
_circuit_breaker = CircuitBreaker()
_retry_wrapper = DhanAPIRetry(_circuit_breaker)


def get_retry_wrapper() -> DhanAPIRetry:
    """Get global retry wrapper instance"""
    return _retry_wrapper


def get_circuit_breaker() -> CircuitBreaker:
    """Get global circuit breaker instance"""
    return _circuit_breaker
