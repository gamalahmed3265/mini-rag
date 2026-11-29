from fastapi import FastAPI,APIRouter
import os


base_router=APIRouter(
    prefix="/api/v1",
    tags=["api_v1"]
)



@base_router.get("/")
async def home():
    app_name=os.getenv("APP_NAME")
    app_verstion=os.getenv("APP_VERSTION")
    return {
        "app_name":app_name,
        "app_verstion":{app_verstion}
    }
    
    
    