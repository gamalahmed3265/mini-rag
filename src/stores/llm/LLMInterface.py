from abc import ABC, abstractmethod

class LLMInterface(ABC):
    def set_generation_model(self,model_id:str):
        