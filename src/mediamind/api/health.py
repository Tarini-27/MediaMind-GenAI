"""Health and Prometheus metrics."""
from fastapi import APIRouter
from fastapi.responses import Response
from prometheus_client import generate_latest, CONTENT_TYPE_LATEST

router=APIRouter()

@router.get('/health')
def health():return {'status':'ok','version':'0.4','agents':'langgraph','mcp_servers':3,'workspace':'role2','upload_size_cap':None}

@router.get('/metrics')
def metrics():return Response(generate_latest(),media_type=CONTENT_TYPE_LATEST)
