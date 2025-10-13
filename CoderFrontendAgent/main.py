from langgraph.graph import StateGraph, START, END
from typing import TypedDict, Annotated
from langchain_core.messages import HumanMessage,AIMessage,SystemMessage
from langchain_nvidia_ai_endpoints import ChatNVIDIA
from dotenv import load_dotenv 
import os
from pydantic import BaseModel,Field
from langchain.prompts import PromptTemplate
import subprocess
import json

load_dotenv()
api_key = os.getenv('NVIDIA_API_KEY')
llm = ChatNVIDIA(
    model='meta/llama-3.1-405b-instruct',  # or use 'openai/gpt-oss-20b' depending on support
    api_key=api_key,
)

with open("CoderFrontendAgent/template.json", "r") as f:
    prompts = json.load(f)

# prompts['base_message']
# prompts['planner']['template']
# prompts['architect']['template']
# prompts['coder']['template']

class state(TypedDict,total=False):
    plan:Annotated[str,Field(description="plan of action")]
    architect:Annotated[str,Field(description="architect of plan, basically how many files are created")]
    coder:Annotated[str,Field(description="code of architect for every file created")]
    
messages= [SystemMessage(content=prompts['base_message'])]


class planner_output(BaseModel):

    steps:Annotated[list[str],Field(description='steps of action')]

llm_plan=llm.with_structured_output(planner_output)

class architect_output(BaseModel):

    mapping:Annotated[dict[str,str],Field(description='dict of filename → description')]

llm_archi=llm.with_structured_output(architect_output)

class coder_output(BaseModel):

    code_mapping:Annotated[dict[str,str],Field(description='dict of filename → code')]

llm_coder=llm.with_structured_output(coder_output)

def planner(state:state):
    ''' plan of action needed'''
    template=prompts['planner']['template']
    prompt=PromptTemplate(
        template=template,
        input_variables=['plan']
        )
    promptformatted = prompt.format(plan=state['plan'])
    messages.append(HumanMessage(content=promptformatted))
    response=llm_plan.invoke(messages)
    messages.append(AIMessage(content=str(response.model_dump())))
    return {'plan':response.steps}

def architect(state:state):
    '''architect of plan, basically how many files are created'''
    template=prompts['architect']['template']
    prompt=PromptTemplate(
        template=template,
        input_variables=['plan']
        )
    promptformatted = prompt.format(plan=state['plan'])
    messages.append(HumanMessage(content=promptformatted))
    response=llm_archi.invoke(messages)
    messages.append(AIMessage(content=str(response.model_dump())))
    return {'architect':response.mapping}

def coder(state:state):
    '''code of architect for every file created'''
    template=prompts['coder']['template']
    prompt=PromptTemplate(
        template=template,
        input_variables=['architect']
        )
    promptformatted = prompt.format(architect=state['architect'])
    messages.append(HumanMessage(content=promptformatted))
    response=llm_coder.invoke(messages)
    messages.append(AIMessage(content=str(response.model_dump())))
    return {'coder':response.code_mapping}

def workflowFirst(intial_state):
    graph=StateGraph(state)
    graph.add_node("planner",planner)
    graph.add_node("architect",architect)
    graph.add_node("coder",coder)

    graph.add_edge(START,'planner')
    graph.add_edge('planner','architect')
    graph.add_edge('architect','coder')
    graph.add_edge('coder',END)

    workflow=graph.compile()
    response=workflow.invoke(intial_state)

    return response

class newstate(TypedDict,total=False):

    statusWriter:bool
    intial_state:dict
    statusExecuter:bool
    folder:str
    response:dict

def writer(state:newstate):
    folder="generated_code"
    os.makedirs(folder, exist_ok=True)
    response=workflowFirst(state['intial_state'])
    for keys ,values in response['coder'].items():
        path = os.path.join(folder, keys)
        with open(path, "w", encoding="utf-8") as f:
            f.write(values)

    return{'statusWriter':True,'folder':folder,'response':response}
    
def executor(state:newstate):
        
        files = os.listdir(state['folder'])
        for file in files:
            if (file.endswith('html') or file.endswith('py')):#reading only first html and py(streamlit)
                path=os.path.join(state['folder'], file)
                html_file = os.path.abspath(path)
                subprocess.run(["open", html_file])
                break
        return{'statusExecuter':True}

def workflowSecond(intial_state):
    graph2=StateGraph(newstate)

    graph2.add_node("writer",writer)
    graph2.add_node("executor",executor)

    graph2.add_edge(START,'writer')
    graph2.add_edge('writer','executor')
    graph2.add_edge('executor',END)

    workflow2=graph2.compile()
    result=workflow2.invoke({'intial_state': intial_state})

    return result['response']


