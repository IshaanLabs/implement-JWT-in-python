import streamlit as st
import asyncio
from mcp import ClientSession
from mcp.client.sse import sse_client
import time

MCP_SERVER_URL = "http://localhost:8000/sse"

st.set_page_config(
    page_title="Web Search & RAG - MCP",
    page_icon="🔍",
    layout="wide"
)

# Custom CSS
st.markdown("""
<style>
    .source-card {
        background-color: #f0f2f6;
        border-radius: 8px;
        padding: 12px;
        margin-bottom: 8px;
        border-left: 4px solid #4CAF50;
    }
    .answer-box {
        background-color: #e8f5e9;
        border-radius: 8px;
        padding: 16px;
        margin: 16px 0;
    }
    .status-connected { color: #4CAF50; font-weight: bold; }
    .status-disconnected { color: #f44336; font-weight: bold; }
</style>
""", unsafe_allow_html=True)



async def check_mcp_connection() -> bool:
    """Check if MCP server is reachable."""
    try:
        async with sse_client(MCP_SERVER_URL) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                return True
    except Exception:
        return False


async def call_mcp_tool(tool_name: str, arguments: dict) -> str:
    async with sse_client(MCP_SERVER_URL) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            result = await session.call_tool(tool_name, arguments=arguments)
            return result.content[0].text


async def list_mcp_tools() -> list:
    """List available tools from MCP server."""
    try:
        async with sse_client(MCP_SERVER_URL) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                tools = await session.list_tools()
                return tools.tools
    except Exception:
        return []


def parse_response(response: str):
    """Parse the MCP response into search results and answer sections."""
    parts = response.split("### Answer:")
    search_section = parts[0] if parts else response
    answer_section = parts[1].strip() if len(parts) > 1 else None
    return search_section, answer_section


# --- Sidebar ---
st.sidebar.title("🔌 MCP Server Status")

if st.sidebar.button("Check Connection"):
    with st.sidebar:
        with st.spinner("Checking..."):
            connected = asyncio.run(check_mcp_connection())
            if connected:
                st.session_state["mcp_connected"] = True
                st.success("✅ Connected to MCP server")
                tools = asyncio.run(list_mcp_tools())
                if tools:
                    st.write("**Available Tools:**")
                    for tool in tools:
                        st.code(f"🔧 {tool.name}", language=None)
            else:
                st.session_state["mcp_connected"] = False
                st.error("❌ Cannot reach MCP server")
                st.write("Make sure to run:")
                st.code("python mcp_server.py", language="bash")

st.sidebar.divider()
st.sidebar.title("ℹ️ About")
st.sidebar.info(
    "This app connects to an MCP server that provides:\n"
    "- 🔍 Web search via Tavily\n"
    "- 📄 Content extraction from URLs\n"
    "- 🤖 RAG-powered answers via Ollama"
)
st.sidebar.divider()
st.sidebar.title("💡 Tips")
st.sidebar.markdown(
    "- Use specific, detailed queries for better results\n"
    "- The system searches, scrapes, and generates — may take a moment\n"
    "- You can also extract content from a specific URL"
)

# --- Main Content ---
st.title("🔍 Web Search & RAG via MCP")
st.caption("Search the web and get AI-generated answers powered by Tavily + Ollama")

# Tabs for different tools
tab_search, tab_extract = st.tabs(["🔎 Search & Answer", "📄 Extract URL Content"])

with tab_search:
    query = st.text_input("Enter your search query", placeholder="e.g. What are the latest features in Python 3.12?")

    col1, col2 = st.columns([1, 5])
    with col1:
        search_clicked = st.button("🚀 Search", type="primary", use_container_width=True)

    if search_clicked and query:
        start_time = time.time()

        status = st.status("Processing your query...", expanded=True)
        with status:
            st.write("🔍 Searching the web...")
            try:
                result = asyncio.run(call_mcp_tool("search_web_tool", {"query": query}))
                elapsed = time.time() - start_time
                status.update(label=f"✅ Completed in {elapsed:.1f}s", state="complete")
            except Exception as e:
                status.update(label="❌ Failed", state="error")
                st.error(f"Error: {str(e)}")
                st.info("Make sure the MCP server is running: `python mcp_server.py`")
                result = None

        if result:
            search_section, answer_section = parse_response(result)

            # Display answer prominently
            if answer_section:
                st.subheader("🤖 AI-Generated Answer")
                st.markdown(f'<div class="answer-box">{answer_section}</div>', unsafe_allow_html=True)
                st.divider()

            # Display search results
            st.subheader("🔗 Sources")
            st.markdown(search_section)

    elif search_clicked and not query:
        st.warning("Please enter a search query.")

with tab_extract:
    url = st.text_input("Enter a URL to extract content", placeholder="https://example.com/article")

    extract_clicked = st.button("📥 Extract", type="primary")

    if extract_clicked and url:
        with st.status("Extracting content...", expanded=True) as status:
            try:
                content = asyncio.run(call_mcp_tool("get_web_content_tool", {"url": url}))
                status.update(label="✅ Content extracted", state="complete")

                st.subheader("📄 Extracted Content")
                st.text_area("Content", value=content, height=400)

                st.download_button(
                    label="💾 Download as text",
                    data=content,
                    file_name="extracted_content.txt",
                    mime="text/plain"
                )
            except Exception as e:
                status.update(label="❌ Failed", state="error")
                st.error(f"Error: {str(e)}")

    elif extract_clicked and not url:
        st.warning("Please enter a URL.")

