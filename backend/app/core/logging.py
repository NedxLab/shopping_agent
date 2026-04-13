import time
from fastapi import Request
import structlog

logger = structlog.get_logger()

async def logging_middleware(request: Request, call_next):
    start_time = time.time()
    
    # Process request
    response = await call_next(request)
    
    process_time = time.time() - start_time
    
    # Log information
    logger.info(
        "request_processed",
        method=request.method,
        url=str(request.url),
        status_code=response.status_code,
        process_time_ms=round(process_time * 1000, 2)
    )
    
    # Adding custom header for tracking
    response.headers["X-Process-Time"] = str(process_time)
    
    return response
