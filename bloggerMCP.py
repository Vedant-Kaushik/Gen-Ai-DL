import requests
import os
from dotenv import load_dotenv
from fastmcp import FastMCP

load_dotenv()

API_KEY = os.getenv("BLOGGER_API_KEY")
BLOG_ID = os.getenv("BLOGGER_BLOG_ID")
OAUTH_TOKEN = os.getenv("OAUTH_TOKEN")
BLOGGER_URL = "https://www.googleapis.com/blogger/v3"

blogids = []
mcp = FastMCP("Blogger")

# ============ READ OPERATIONS (API Key Only) ============

@mcp.tool()
def bloginfo():
    """Get blog information"""
    url = f"{BLOGGER_URL}/blogs/{BLOG_ID}"
    params = {"key": API_KEY}
    response = requests.get(url, params=params)
    return response.json()

@mcp.tool()
def listallposts():
    """List all blog posts"""
    url = f"{BLOGGER_URL}/blogs/{BLOG_ID}/posts"
    params = {"key": API_KEY}
    response = requests.get(url, params=params)
    return [{'id': i['id'], 'content': i['content']} for i in response.json()['items']]

@mcp.tool()
def searchposts(query):
    """Search for posts by query"""
    url = f"{BLOGGER_URL}/blogs/{BLOG_ID}/posts/search"
    params = {"key": API_KEY, "q": query}
    response = requests.get(url, params=params)
    return response.json()

# ============ WRITE OPERATIONS (OAuth Token Required) ============

@mcp.tool()
def createpost(title, content):
    """Create a new blog post"""
    url = f"{BLOGGER_URL}/blogs/{BLOG_ID}/posts"
    headers = {"Authorization": f"Bearer {OAUTH_TOKEN}", "Content-Type": "application/json"}
    data = {
        "title": title,
        "content": content
    }
    response = requests.post(url, headers=headers, json=data)
    
    if response.status_code == 200:
        post_data = response.json()
        new_post_id = post_data.get('id')
        blogids.append(new_post_id)
        return {
            "status": "success",
            "post_id": new_post_id,
            "post_url": post_data.get('url'),
            "message": f"Post created successfully with ID: {new_post_id}"
        }
    else:
        error_msg = response.json().get('error', {}).get('message', 'Unknown error')
        return {
            "status": "error",
            "code": response.status_code,
            "error": error_msg
        }

@mcp.tool()
def updatepost(post_id, title, content):
    """Update an entire blog post"""
    url = f"{BLOGGER_URL}/blogs/{BLOG_ID}/posts/{post_id}"
    headers = {"Authorization": f"Bearer {OAUTH_TOKEN}", "Content-Type": "application/json"}
    data = {
        "title": title,
        "content": content
    }
    response = requests.put(url, headers=headers, json=data)
    
    if response.status_code == 200:
        return {"status": "success", "message": f"Post {post_id} updated"}
    else:
        error_msg = response.json().get('error', {}).get('message', 'Unknown error')
        return {"status": "error", "code": response.status_code, "error": error_msg}

@mcp.tool()
def partialupdate(post_id, content):
    """Partially update a blog post (any fields)"""
    url = f"{BLOGGER_URL}/blogs/{BLOG_ID}/posts/{post_id}"
    headers = {"Authorization": f"Bearer {OAUTH_TOKEN}", "Content-Type": "application/json"}
    data = {
        "content": content
    }
    
    response = requests.patch(url, headers=headers, json=data)
    
    if response.status_code == 200:
        return {"status": "success", "message": f"Post {post_id} patched"}
    else:
        error_msg = response.json().get('error', {}).get('message', 'Unknown error')
        return {"status": "error", "code": response.status_code, "error": error_msg}

@mcp.tool()
def deletepost(post_id):
    """Delete a blog post"""
    url = f"{BLOGGER_URL}/blogs/{BLOG_ID}/posts/{post_id}"
    headers = {"Authorization": f"Bearer {OAUTH_TOKEN}"}
    response = requests.delete(url, headers=headers)
    
    if response.status_code == 204:
        return {"status": "success", "message": f"Post {post_id} deleted"}
    else:
        try:
            error_msg = response.json().get('error', {}).get('message', 'Unknown error')
        except:
            error_msg = response.text
        return {"status": "error", "code": response.status_code, "error": error_msg}

if __name__ == "__main__":
    mcp.run()
