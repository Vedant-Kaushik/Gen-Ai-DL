from langgraph.graph import StateGraph, START, END
from typing import TypedDict, Annotated
from langchain_core.messages import BaseMessage, HumanMessage
from langchain_google_genai import ChatGoogleGenerativeAI
from langgraph.graph.message import add_messages
from dotenv import load_dotenv 
from langgraph.checkpoint.sqlite import SqliteSaver
import sqlite3
from langchain_community.tools import DuckDuckGoSearchRun
from langgraph.prebuilt.tool_node import ToolNode, tools_condition
import asyncio
from langchain_mcp_adapters.client import MultiServerMCPClient
from langchain_community.vectorstores import Chroma
from langchain_core.tools import tool
from langchain_community.document_loaders import PyPDFLoader
from langchain.text_splitter import RecursiveCharacterTextSplitter


SERVERS = { 
    "vscode-mcp-server": {
      "transport": "stdio",
      "command": "npx",
      "args": ["mcp-remote@next", "http://localhost:3000/mcp"],
      "env": {}
    },
    "github": {
      "transport": "stdio",
      "command": "docker",
      "args": [
        "run",
        "-i",
        "--rm",
        "-e",
        "GITHUB_PERSONAL_ACCESS_TOKEN",
        "ghcr.io/github/github-mcp-server"
      ],
      "env": {
        "GITHUB_PERSONAL_ACCESS_TOKEN": "github_pat_.....yObPsQESNHVKRZXHoJHxnFGf"
      }
    }
}
client = MultiServerMCPClient(SERVERS)

load_dotenv()
llm=ChatGoogleGenerativeAI(model='gemini-1.5-flash')

class ChatState(TypedDict):

    messages: Annotated[list[BaseMessage], add_messages]

conn = sqlite3.connect(database="checkpoints.db", check_same_thread=False)
checkpointer = SqliteSaver(conn)

#tools
tools=[DuckDuckGoSearchRun(region='us-en')]
llm_tools=llm.bind_tools(tools)

def retrieve_all_threads():
    all_threads = set()
    for checkpoint in checkpointer. list(None):
        all_threads.add (checkpoint.config['configurable']['thread_id'])
    return list(all_threads)

def chat_node(state: ChatState):
    ''' return output in proper human readable format '''
    # take user query from state
    messages = state['messages']

    # send to llm
    response = llm.invoke(messages)

    # response store state
    return {'messages': [response]}

tool_node=ToolNode(tools=tools) 

def graph():
    graph = StateGraph(ChatState)

    # add nodes
    graph.add_node('chat_node', chat_node)
    graph.add_node('tools',tool_node)
    graph.add_edge(START, 'chat_node')
    graph.add_conditional_edges('chat_node',tools_condition)
    graph.add_edge('tools','chat_node') 
    
    workflow = graph.compile(checkpointer=checkpointer)
    return workflow


def chatting():
    workflow=graph()
    
    textinput=input("ask somehting = ")
    if textinput.strip().lower() in['bye','exit']:
        return 'Goodbye!  Have a great day.'
    initial_state = {
        'messages': [HumanMessage(content=textinput)]
    }
    config2 = {"configurable": {"thread_id": "therad-1"}}
    
    ans=workflow.invoke(initial_state,config=config2)['messages'][-1].content
    return ans
    #print('AI:',ans)


if __name__=="__main__":
    print(chatting())

chatbot=graph()


