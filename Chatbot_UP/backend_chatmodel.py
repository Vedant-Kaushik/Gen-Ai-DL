from langgraph.graph import StateGraph, START
from typing import TypedDict, Annotated
from langchain_core.messages import BaseMessage, HumanMessage
from langchain_google_genai import ChatGoogleGenerativeAI, GoogleGenerativeAIEmbeddings
from langgraph.graph.message import add_messages
from dotenv import load_dotenv 
from langgraph.checkpoint.sqlite import SqliteSaver 
import sqlite3
import glob, os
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
        "GITHUB_PERSONAL_ACCESS_TOKEN": "<token>"
      }
    }
}
client = MultiServerMCPClient(SERVERS)

load_dotenv()
llm = ChatGoogleGenerativeAI(model='gemini-2.5-flash')

llm_embed = GoogleGenerativeAIEmbeddings(
    model="models/gemini-embedding-001",
    task_type="RETRIEVAL_DOCUMENT",  
)

class ChatState(TypedDict):
    messages: Annotated[list[BaseMessage], add_messages]

def get_checkpointer():
    """Returns the synchronous SqliteSaver"""
    conn = sqlite3.connect("checkpoints.db", check_same_thread=False)
    return SqliteSaver(conn)

@tool
def RAG(query:str):
    '''Retrieve relevant information from the pdf document.
    Use this tool when the user asks factual / conceptual questions that might be answered from the stored documents.'''

    pdf_files = glob.glob("uploaded_pdfs/*.pdf")
    
    if len(pdf_files) > 1:
        pdf_files.sort(key=lambda x: os.path.getmtime(x), reverse=True)
        latest = pdf_files[0]
        for old in pdf_files[1:]:
            os.remove(old)
        pdf_files = [latest]
    if not pdf_files:
        return {"error": "No PDFs found in uploaded_pdfs/ directory."}

    pdf_path = pdf_files[0]
    loader = PyPDFLoader(pdf_path)
    docs = loader.load()

    splitter = RecursiveCharacterTextSplitter(chunk_size=800, chunk_overlap=100)
    chunks = splitter.split_documents(docs)

    vector_store = Chroma.from_documents(chunks, llm_embed)
    retriever = vector_store.as_retriever(search_type="mmr", search_kwargs={"k": 10})

    relevant_docs = retriever.invoke(query)

    content = []
    metadata = []
    for doc in relevant_docs:
        content.append(doc.page_content)
        metadata.append(doc.metadata)

    return {
        "Query": query,
        "content": content,
        "metadata": metadata
    }

async def tool_llm_bind():
    tools1 = await client.get_tools()
    tools2=[DuckDuckGoSearchRun(region='us-en'),RAG]
    tools=list(tools1)+tools2
    llm_tools=llm.bind_tools(tools)
    return llm_tools,tools

_tools_cache = None
_llm_tools_cache = None

async def initialize_tools():
    global _tools_cache, _llm_tools_cache
    if _tools_cache is None:
        _llm_tools_cache, _tools_cache = await tool_llm_bind()
    return _llm_tools_cache, _tools_cache


def retrieve_all_threads():
    all_threads = set()
    checkpointer = get_checkpointer()
    for checkpoint in checkpointer.list(None):
        all_threads.add (checkpoint.config['configurable']['thread_id'])
    return list(all_threads)

def chat_node(state: ChatState):
    ''' return output in proper human readable format '''
    messages = state['messages']
    llm_tools, _ = asyncio.run(initialize_tools())
    response = llm_tools.invoke(messages)  
    
    return {'messages': [response]}


async def graph():
    _,tools=await tool_llm_bind()
    graph = StateGraph(ChatState)

    graph.add_node('chat_node', chat_node)
    graph.add_node('tools',ToolNode(tools))

    graph.add_edge(START, 'chat_node')
    graph.add_conditional_edges('chat_node',tools_condition)
    graph.add_edge('tools','chat_node') 
    
    checkpointer = get_checkpointer()
    workflow = graph.compile(checkpointer=checkpointer)
    return workflow


async def initialize_chatbot():
    """Initialize and return the chatbot graph (LangGraph)"""
    return await graph()


def get_chatbot():
    """Sync wrapper to get the chatbot - call this from Streamlit"""
    return asyncio.run(initialize_chatbot())

chatbot = get_chatbot()

def chatting():
    
    # Use the global synchronous workflow instance
    workflow = chatbot 
    textinput = input("ask somehting = ")
    if textinput.strip().lower() in['bye','exit']:
        return 'Goodbye! Have a great day.'
    
    initial_state = {
        'messages': [HumanMessage(content=textinput)]
    }
    config1 = {"configurable": {"thread_id": "test_thread"}}
    
    # CORRECT: Use the synchronous invoke method on the workflow
    ans = workflow.invoke(initial_state, config=config1)
    ans = ans['messages'][-1].content
    return ans


if __name__=="__main__":
    print(chatting())