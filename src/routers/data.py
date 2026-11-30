from fastapi import FastAPI,APIRouter,Depends,UploadFile,status
from fastapi.responses import JSONResponse
from helpers.config import get_settings,Settings
from controllers import DataController,ProjectController
import aiofiles
from models import ReponseSignal
import os
data_router=APIRouter(
    prefix="/api/v1/data",
    tags=["api_v1","data"]
)



@data_router.post("/upload/{project_id}")
async def upload_data(project_id:str,
                    file:UploadFile,
                    app_settings:Settings=Depends(get_settings)):
    
    # validate the file properties
    data_controller=DataController()
    is_valid,result_signal=DataController().validate_uploaded_file(file=file)
    
    if not is_valid:
        return JSONResponse(
            content={
                    "result_signal":result_signal

                },
            status_code=status.HTTP_400_BAD_REQUEST
        )
    
    project_dir_path=ProjectController().get_project_path(project_id=project_id)
    
    file_path=data_controller.generate_unique_filename(orig_file_name=file.filename,project_id=project_id)
    
    async with aiofiles.open(file_path,"wb") as f:
        while chunk :=await file.read(app_settings.FILE_DEFAULT_CHUNK_SIZE):
            await f.write(chunk)
            
            
    return JSONResponse(
        content={
        "signal":ReponseSignal.FILE_UPLOAD_SUCCESS.value,
        })
    