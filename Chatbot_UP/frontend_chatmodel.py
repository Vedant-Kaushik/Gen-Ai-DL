import streamlit as st
import backend_chatmodel as backend
from langchain_core.messages import HumanMessage, ToolMessage
import uuid
import os

# *********************************** Session State Setup (Pre-run) ***********************************

if 'chatbot' not in st.session_state:
    st.session_state['chatbot'] = backend.get_chatbot() 

if 'chat_threads' not in st.session_state:
    st.session_state['chat_threads'] = backend.retrieve_all_threads()

# *********************************** Utility Functions ***********************************

def generate_thread_id():
    return str(uuid.uuid4())

def reset_chat():
    thread_id = generate_thread_id()
    st.session_state['thread_id'] = thread_id
    add_thread(thread_id)
    st.session_state['message_history'] = []

def add_thread(thread_id):
    if thread_id not in st.session_state['chat_threads']:
        st.session_state['chat_threads'].append(thread_id)

def load_conversation(thread_id):
    try:
        messages = st.session_state['chatbot'].get_state(config={'configurable': {'thread_id': thread_id}}).values['messages']
        temp_messages = []
        for msg in messages:
            role = 'user' if isinstance(msg, HumanMessage) else 'assistant'
            temp_messages.append({'role': role, 'content': msg.content})
        return temp_messages
    except Exception as e:
        return []

def save_uploaded_pdf(uploaded_file):
    """Save uploaded PDF to uploaded_pdfs/ directory"""
    os.makedirs("uploaded_pdfs", exist_ok=True)
    
    file_path = os.path.join("uploaded_pdfs", uploaded_file.name)
    with open(file_path, "wb") as f:
        f.write(uploaded_file.getbuffer())
    
    return file_path


# *********************************** Session State Setup (Post-run) ***********************************

if 'message_history' not in st.session_state:
    st.session_state['message_history'] = []

if 'thread_id' not in st.session_state:
    st.session_state['thread_id'] = generate_thread_id()

if 'ingested_docs' not in st.session_state:
    st.session_state['ingested_docs'] = {}

if 'used_tools' not in st.session_state:
    st.session_state['used_tools'] = []

add_thread(st.session_state['thread_id'])

thread_key = str(st.session_state['thread_id'])
thread_docs = st.session_state['ingested_docs'].setdefault(thread_key, {})
threads = st.session_state['chat_threads'][::-1]
selected_thread = None


# *********************************** Sidebar UI ***********************************

st.sidebar.title("LangGraph RAG Chatbot")
st.sidebar.markdown(f"**Thread ID:** `{thread_key[:8]}...`")

if st.sidebar.button("➕ New Chat", use_container_width=True):
    reset_chat()
    st.rerun()

# PDF Upload Section
st.sidebar.markdown("---")
st.sidebar.subheader("📄 PDF Upload")

uploaded_pdf = st.sidebar.file_uploader("Upload a PDF for this chat", type=["pdf"])
if uploaded_pdf:
    if uploaded_pdf.name in thread_docs:
        st.sidebar.info(f"✅ `{uploaded_pdf.name}` already indexed")
    else:
        file_path = save_uploaded_pdf(uploaded_pdf)
        st.sidebar.success(f"✅ Uploaded: {uploaded_pdf.name}")
        thread_docs[uploaded_pdf.name] = {
            'filename': uploaded_pdf.name,
            'path': file_path
        }

if thread_docs:
    st.sidebar.subheader("📋 Indexed PDFs")
    for doc_name, doc_info in thread_docs.items():
        st.sidebar.write(f"• {doc_name}")

if st.sidebar.button("🗑️ Clear All PDFs", use_container_width=True):
    import shutil
    if os.path.exists("uploaded_pdfs"):
        shutil.rmtree("uploaded_pdfs")
        os.makedirs("uploaded_pdfs", exist_ok=True)
    thread_docs.clear()
    st.session_state['used_tools'] = []
    st.sidebar.success("✅ PDFs cleared!")
    st.rerun()

# Past Conversations Section
st.sidebar.markdown("---")
st.sidebar.subheader("📚 Past Conversations")
if not threads:
    st.sidebar.write("No past conversations yet.")
else:
    for thread_id in threads:
        if st.sidebar.button(str(thread_id)[:], key=f"side-thread-{thread_id}", use_container_width=True):
            selected_thread = thread_id

# Tools Used Section
if st.session_state['used_tools']:
    st.sidebar.markdown("---")
    st.sidebar.subheader("🛠️ Tools Used")
    for tool in st.session_state['used_tools']:
        st.sidebar.info(tool)


# *********************************** Main UI ***********************************

st.title("💬 RAG,MCP Chatbot\nBuilt on LangGraph")

if thread_docs:
    st.info(f"📚 {len(thread_docs)} PDF(s) indexed - RAG enabled!")

# Display message history
for message in st.session_state['message_history']:
    with st.chat_message(message['role']):
        st.markdown(message['content'])

# Input box
user_input = st.chat_input("Type here...")

if user_input:
    # Show user message immediately
    st.session_state['message_history'].append({'role': 'user', 'content': user_input})
    with st.chat_message("user"):
        st.markdown(user_input)

    # Call LangGraph backend
    CONFIG = {'configurable': {'thread_id': thread_key}}
    
    with st.chat_message("assistant"):
        status_holder = {"box": None}
        full_response = ""
        
        for chunk, _ in st.session_state['chatbot'].stream(
            {"messages": [HumanMessage(content=user_input)]},
            config=CONFIG,
            stream_mode="messages"
        ):
            if hasattr(chunk, 'content'):
                content = chunk.content
                
                # Handle ToolMessage - show tool status
                if isinstance(chunk, ToolMessage):
                    tool_name = getattr(chunk, "name", "Tool")
                    if tool_name not in st.session_state['used_tools']:
                        st.session_state['used_tools'].append(f"🔧 {tool_name}")
                    
                    if status_holder["box"] is None:
                        status_holder["box"] = st.status(f"🔧 Using `{tool_name}`...", expanded=True)
                    else:
                        status_holder["box"].update(
                            label=f"🔧 Using `{tool_name}`...",
                            state="running",
                            expanded=True,
                        )
                
                # SKIP RAG/Tool JSON outputs - don't display raw output
                if isinstance(content, str) and content.startswith('{'):
                    if '"Query"' in content or 'tool_name' in content:
                        continue
                
                # Only display clean text responses
                if isinstance(content, str) and not content.startswith('{'):
                    full_response += content
        
        # Close tool status box
        if status_holder["box"] is not None:
            status_holder["box"].update(label="✅ Complete", state="complete", expanded=False)
        
        # Display final response
        st.markdown(full_response)

    # Append AI response to history
    st.session_state['message_history'].append({'role': 'assistant', 'content': full_response})

st.divider()

# Handle thread selection
if selected_thread:
    st.session_state['thread_id'] = selected_thread
    messages = load_conversation(selected_thread)
    st.session_state['message_history'] = messages
    st.session_state['ingested_docs'].setdefault(str(selected_thread), {})
    st.rerun()