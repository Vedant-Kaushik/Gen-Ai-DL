from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, BaseMessage
from langchain_google_genai import ChatGoogleGenerativeAI
from dotenv import load_dotenv 
import time
import asyncio
from langchain_mcp_adapters.client import MultiServerMCPClient
from langgraph.graph import StateGraph, START
from typing import TypedDict, Annotated
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode, tools_condition
from langchain_core.tools import tool
import logging,json

logging.getLogger('langchain_mcp_adapters').setLevel(logging.ERROR)
logging.getLogger('mcp').setLevel(logging.ERROR)
logging.getLogger('mcp_remote').setLevel(logging.ERROR)
logging.getLogger('asyncio').setLevel(logging.ERROR)
logging.basicConfig(level=logging.ERROR, format='')


# Initialize MCP client with proper path configuration
DESKTOP = "/Users/vedantkaushik/Desktop"
DOWNLOADS = "/Users/vedantkaushik/Downloads"

client = MultiServerMCPClient(
    {
    "vscode-mcp-server": {
        "transport": "stdio",
        "command": "npx",
        "args": ["mcp-remote@next", "http://localhost:3000/mcp"],
        "env": {}
    },
    "filesystem": {
        "transport": "stdio",
        "command": "npx",
        "args": [
            "-y",
            "@modelcontextprotocol/server-filesystem",
            DESKTOP,
            DOWNLOADS
        ]
    }
    }
)

class ChatState(TypedDict):
    messages: Annotated[list[BaseMessage], add_messages]

load_dotenv()
llm = ChatGoogleGenerativeAI(model='gemini-2.5-flash')


ORANGE = '\033[38;5;200m'
BRIGHT_ORANGE = '\033[38;5;208m'
RESET = '\033[0m'
BOLD = '\033[1m'

with open("template.json", "r") as f:
    data = json.load(f)['temp']
# Vedant Code ASCII Art - Blocky Style
vedant_art = f"""{BRIGHT_ORANGE}{BOLD}
██╗   ██╗███████╗██████╗  █████╗ ███╗   ██╗████████╗
██║   ██║██╔════╝██╔══██╗██╔══██╗████╗  ██║╚══██╔══╝
██║   ██║█████╗  ██║  ██║███████║██╔██╗ ██║   ██║   
╚██╗ ██╔╝██╔══╝  ██║  ██║██╔══██║██║╚██╗██║   ██║   
 ╚████╔╝ ███████╗██████╔╝██║  ██║██║ ╚████║   ██║   
  ╚═══╝  ╚══════╝╚═════╝ ╚═╝  ╚═╝╚═╝  ╚═══╝   ╚═╝   
                                                    
 ██████╗ ██████╗ ██████╗ ███████╗
██╔════╝██╔═══██╗██╔══██╗██╔════╝
██║     ██║   ██║██║  ██║█████╗  
██║     ██║   ██║██║  ██║██╔══╝  
╚██████╗╚██████╔╝██████╔╝███████╗
 ╚═════╝ ╚═════╝ ╚═════╝ ╚══════╝
{RESET}"""


print(vedant_art)


async def build_graph():

    tools = await client.get_tools()

    llm_with_tools = llm.bind_tools(tools)
    
    # nodes
    async def chat_node(state: ChatState):

        messages = state["messages"]   
        response = await llm_with_tools.ainvoke(messages)
        if hasattr(response, 'content') and response.content:
            for char in response.content:
                time.sleep(0.01)
                print(char, end="", flush=True)
        return {'messages': [response]}
 

    tool_node = ToolNode(tools)

    # defining graph and nodes
    graph = StateGraph(ChatState)

    graph.add_node("chat_node", chat_node)
    graph.add_node("tools", tool_node)

    # defining graph connections
    graph.add_edge(START, "chat_node")
    graph.add_conditional_edges("chat_node", tools_condition)
    graph.add_edge("tools", "chat_node")

    chatbot = graph.compile()
    
    return chatbot


async def main():
    chatbot = await build_graph()
    history = []
    history.append(SystemMessage(content=data)
    )
    
    while True:
        inpt = input("user-> ").strip()
        history.append(HumanMessage(content=inpt))
        if inpt.lower() in ['bye', 'exit']:
            break
        
        result = await chatbot.ainvoke({"messages": history})
        
        # Add only the new messages to history
        for msg in result["messages"]:
            if msg not in history:
                history.append(msg)
        
        print()
        
if __name__ == '__main__':
    asyncio.run(main())