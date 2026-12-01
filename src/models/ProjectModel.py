from .BaseDataModel import BaseDataModel
from .db_schemes import Project
from .enums.DataBaseEnum import DataBaseEnum


class ProjectModel(BaseDataModel):
    def __init__(self, db_client):
        super().__init__(db_client)
        
        self.collection=self.db_client[DataBaseEnum.COLLECTION_CHUNK_NAME.value]
        
    async def create_project(self,project:Project):
        result=await self.collection.insert_one(project.model_dump(by_alias=True,exclude_unset=True))
        project._id=result.inserted_id
        return project
    
    async def get_project_or_create_one(self,project_id:Project):
        # find it 
        record=await self.collection.find_one({
            "project_id":project_id
        })
        
        if record is None :
            # create one
            project=Project(project_id=project_id)
            project=await self.create_project(project=project)
            return project
        
        return Project(**record)
    
    async def get_all_projects(self,page:int=1,page_size:int=10):
        #count total number of documents
        total_documents=await self.collection.count_documents({})
        
        # calculate total numbers of pages
        total_pages=total_documents//page_size
        if total_pages %page_size>0:
            total_pages+=1
            
        cursor=self.collection.find().skip((page-1)*page_size).limit(page_size)
        
        projects=[]
        
        async for document in cursor:
            projects.append(Project(**document))
            
        
        #  projects=[
        #         Project(**document)
        #         async for document in cursor
        #             ]
        return projects,total_pages