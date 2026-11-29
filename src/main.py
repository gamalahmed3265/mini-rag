from fastapi import FastAPI
from dotenv import load_dotenv
load_dotenv(".env")

from routers import base


app=FastAPI()


app.include_router(base.base_router)
