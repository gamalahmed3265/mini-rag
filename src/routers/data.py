from fastapi import FastAPI,APIRouter,Depends,UploadFile,status
from fastapi.responses import JSONResponse
from helpers.config import get_settings,Settings
from controllers import DataController,ProjectController,ProceessController
import aiofiles
from models import ReponseSignal
import logging
from .schemes.data import ProceessRequest
logger=logging.getLogger("uvicorn.error")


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
        
    file_path,file_id=data_controller.generate_unique_filepath(orig_file_name=file.filename,project_id=project_id)
    
    try:
        async with aiofiles.open(file_path,"wb") as f:
            while chunk :=await file.read(app_settings.FILE_DEFAULT_CHUNK_SIZE):
                await f.write(chunk)
            
    except Exception as e:
        logger.error(f"Error While Uploading file: {e}")
        return JSONResponse(
                content={
                "signal":ReponseSignal.FILE_UPLOAD_FAILED.value,
                })
        
    return JSONResponse(
        content={
        "signal":ReponseSignal.FILE_UPLOAD_SUCCESS.value,
        "file_id":file_id
        })
    

@data_router.post("/process/{project_id}")
async def process_endpoint(project_id:str,proceess_request:ProceessRequest):
    file_id=proceess_request.file_id
    chunk_size=proceess_request.chunk_size
    overlap_size=proceess_request.overlap_size
    do_reset=proceess_request.do_reset
    
    proceess_controller=ProceessController(project_id=project_id)
    
    file_content=proceess_controller.get_file_content(file_id)
    
    file_chunks=proceess_controller.process_file_content(
        chunk_size=chunk_size,
        file_content=file_content,
        file_id=file_id,
        overlap_size=overlap_size)
    
    if file_chunks is None or len(file_chunks)==0:
        
        return JSONResponse(
            content={
                    "signal":ReponseSignal.PROCESSING_FAILED.value
                },
            status_code=status.HTTP_400_BAD_REQUEST
        )
    return file_chunks



