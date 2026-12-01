from fastapi import FastAPI,APIRouter,Depends,UploadFile,status,Request
from fastapi.responses import JSONResponse
from helpers.config import get_settings,Settings
from controllers import DataController,ProjectController,ProceessController
import aiofiles
from models import ReponseSignal
import logging
from .schemes.data import ProceessRequest
from models.ProjectModel import ProjectModel
from models.db_schemes import DataChunk,Asset
from models.ChunkModel import ChunkModel
from models.AssetModel import AssetModel
from models.enums.AssetTypeEnum import AssetTypeEnum
import os

logger=logging.getLogger("uvicorn.error")


data_router=APIRouter(
    prefix="/api/v1/data",
    tags=["api_v1","data"]
)



@data_router.post("/upload/{project_id}")
async def upload_data(request:Request,project_id:str,
                    file:UploadFile,
                    app_settings:Settings=Depends(get_settings)):
    
    project_model=await ProjectModel.create_project(db_client=request.app.db_client)
    
    project=await project_model.get_project_or_create_one(project_id=project_id)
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
    # store asset in database
    asset_model=await AssetModel.create_project(db_client=request.app.db_client)

    asset_resource=Asset(
        asset_project_id=project.id,
        asset_type=AssetTypeEnum.FILE.value,
        asset_name=file_id,
        asset_size=os.path.getsize(file_path),
    )
    asset_record=await asset_model.create_Asset(asset_resource)
    
    
    return JSONResponse(
        content={
        "signal":ReponseSignal.FILE_UPLOAD_SUCCESS.value,
        "file_id":str(asset_record.id),
        # "file_id":file_id,
        # "project_id":str(project._id)
        })
    

@data_router.post("/process/{project_id}")
async def process_endpoint(request:Request,project_id:str,proceess_request:ProceessRequest):
    
    project_model=await ProjectModel.create_instance(db_client=request.app.db_client)
        
    project=await project_model.get_project_or_create_one(project_id=project_id)
    
    
    # file_id=proceess_request.file_id
    chunk_size=proceess_request.chunk_size
    overlap_size=proceess_request.overlap_size
    do_reset=proceess_request.do_reset
    
    asset_model=await AssetModel.create_project(db_client=request.app.db_client)
    
    project_files_ids={}
    if proceess_request.file_id:
        asset_record=await asset_model.get_asset_record(project.id,proceess_request.file_id)
        
        if asset_record is None:
            return JSONResponse(
                content={
                "signal":ReponseSignal.FILE_ID_ERROR.value,
                },
                status_code=status.HTTP_400_BAD_REQUEST)
            
        project_files_ids={
            asset_record.id:proceess_request.file_id
        }
    else:
        
        project_files=await asset_model.get_all_project_assets(
            asset_project_id=project.id,
            asset_type=AssetTypeEnum.FILE.value
            )
        project_files_ids={
            recorde.id:recorde.asset_name
            for recorde in project_files
        }
        
    if len(project_files_ids)==0:
        return JSONResponse(
            content={
            "signal":ReponseSignal.NO_FILE_ERROR.value,
            },
            status_code=status.HTTP_400_BAD_REQUEST)
    
    proceess_controller=ProceessController(project_id=project_id)
    
    no_records=0
    no_files=0
    # create instance from ChunkModel
    chunk_model=await ChunkModel.create_instance(
                db_client=request.app.db_client
            )
    # delete_chunks
    if do_reset==1:
        _=await chunk_model.delete_chunks_by_project_id(project_id=project_id)
        
    for asset_id,file_id in project_files_ids.items():
        file_content=proceess_controller.get_file_content(file_id)
        
        if file_content is None :
            logger.error(f"Error While Processing file: ${file_id}")
            continue
        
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
        # return file_chunks
        
        file_chunks_recorders=[
            DataChunk(
                chunk_metadata=chunk.chunk_metadata,
                chunk_order=i+1,
                chunk_project_id=chunk.chunk_project_id,
                chunk_text=project.id,
                chunk_asset_id=asset_id
            )
            for i,chunk in enumerate(file_chunks)
        ]        

        no_records+=chunk_model.insrt_many_chunks(chunks=file_chunks_recorders)
        no_files+=1
        
    return JSONResponse(
        content={
        "signal":ReponseSignal.PROCESSING_SUCCESS.value,
        "inserted_chunks":no_records,
        "processed_files":no_files
        })