from .BaseController import BaseController
from fastapi import UploadFile

from models import ReponseSignal

class DataController(BaseController):
    
    def __init__(self):
        super().__init__()
        self.size_scale=1048576 #convert MB to Bytes
    def validate_uploaded_file(self,file:UploadFile):
        
        if file.content_type not in self.app_settings.FILE_ALLOWED_TYPES:
            return False ,ReponseSignal.FILE_TYPE_NOT_SUPPORTED.value
        if file.size > self.app_settings.FILE_MAX_SIZE:
            return False,ReponseSignal.FILE_SIZE_EXCEEDED.value
        
        
        return True,ReponseSignal.FILE_UPLOAD_SUCCESS.value