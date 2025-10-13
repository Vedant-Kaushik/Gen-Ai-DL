import streamlit as st
import requests
from dotenv import load_dotenv
import os
from langchain_nvidia_ai_endpoints import ChatNVIDIA
import json
from langchain_core.messages import AIMessage

load_dotenv()
api_key = os.getenv('NVIDIA_API_KEY')

llm = ChatNVIDIA(
    model='meta/llama-3.1-405b-instruct',
    api_key=api_key,
)
# FastAPI backend URL
BASE_URL = "http://localhost:8000"

# Initialize session state for messages
if "messages" not in st.session_state:
    st.session_state.messages = []

# Streamlit app title
st.title("Frontend Generator with LLM")

# Display message history
st.header("Prompt History")
if st.session_state.messages:
    for message in st.session_state.messages:
        with st.chat_message("user"):
            st.write(f"**Prompt:** {message}")
else:
    st.info("No prompts submitted yet.")

# Form to submit a new prompt
st.header("Enter Your Prompt")
with st.form(key="prompt_form"):
    prompt = st.text_area("Prompt", placeholder="Enter the UI design prompt here...")
    submit_button = st.form_submit_button(label="Generate Workflow")

    if submit_button:
        if not prompt.strip():
            st.error("Please enter a valid prompt.")
        else:
            # Add prompt to messages history
            st.session_state.messages.append(prompt)

            # Send prompt to FastAPI backend
            payload = {"prompt": prompt}
            try:

                response = requests.post(f"{BASE_URL}/execute", json=payload)
                if response.status_code == 200:
                    
                    with st.chat_message("assistant"):
                        
                        combined_bytes = b''.join(response)
                        response_string = combined_bytes.decode('utf-8')
                        response_dict = json.loads(response_string)
                        response_string=json.dumps(response_dict, indent=2)
                        template=f'this is the response by other llms send this response in refined way along with code to the use ,response:{response_string}'
                        st.write(llm.invoke(template).content)

                else:
                    st.error(f"Error: {response.text}")
            except requests.exceptions.RequestException as e:
                st.error(f"Failed to connect to backend: {e}")

# Optional: Clear message history
if st.button("Clear History"):
    st.session_state.messages = []
    st.rerun()