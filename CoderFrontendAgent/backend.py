from fastapi import FastAPI
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from typing import Annotated
from CoderFrontendAgent.main import workflowSecond

app = FastAPI()

# pydantic model to validate incoming data
class UserInput(BaseModel):

    prompt: Annotated[str, Field(...,description='Whatever ui you want to design')]
 
@app.post('/execute')
def generate_workflow(data: UserInput):
    
    initial_state={'plan':data.prompt}

    result=workflowSecond(initial_state)  

    return JSONResponse(content=result,status_code=200)
