import os
print(f"Executing: {os.path.basename(__file__)}")

import base64
import json
import time
import requests
import zipfile
import io
import certifi
from openai import OpenAI
from langchain_openai import ChatOpenAI, OpenAIEmbeddings
import httpx
from dotenv import load_dotenv, set_key
import uuid
import authentication_provider

# Module-level state
aia_base_url = "https://aia.gateway.dell.com/genai/dev/v1"
headers = {}
token = None
_certs_initialized = False


def _is_token_valid():
    """Check if the cached token is still valid by decoding its JWT expiry."""
    global token
    if token is None:
        return False
    try:
        payload_b64 = token.split('.')[1]
        payload_b64 += '=' * (4 - len(payload_b64) % 4)
        payload = json.loads(base64.b64decode(payload_b64))
        exp = payload.get('exp', 0)
        return time.time() < (exp - 60)
    except Exception:
        return False


def _initialize(env_file='.env'):
    """Initialize the module - runs once on import."""
    global token, headers, _certs_initialized

    load_dotenv(env_file, override=True)

    if not _certs_initialized:
        dell_cert_url = "https://pki.dell.com//Dell%20Technologies%20PKI%202018%20B64_PEM.zip"
        print("Downloading Dell certificates...")
        response = requests.get(dell_cert_url)
        response.raise_for_status()
        cert_path = certifi.where()
        with zipfile.ZipFile(io.BytesIO(response.content)) as z:
            for name in z.namelist():
                if name.endswith('.pem'):
                    cert_content = z.read(name).decode('utf-8')
                    with open(cert_path, "a") as bundle:
                        bundle.write("\n" + cert_content + "\n")
        print("Certificates added successfully.")
        _certs_initialized = True

    if token is None:
        token = os.getenv("SSO_TOKEN")

    if not _is_token_valid():
        auth_provider = authentication_provider.AuthenticationProvider()
        token = auth_provider.generate_auth_token()
        set_key(env_file, "SSO_TOKEN", token)
        headers = {
            "x-correlation-id": str(uuid.uuid4()),
            'accept': '*/*',
            'Content-Type': 'application/json',
            'Authorization': f'Bearer {token}'
        }
        print("Token refreshed.")
    else:
        print("Using cached token.")
        headers = {
            "x-correlation-id": str(uuid.uuid4()),
            'accept': '*/*',
            'Content-Type': 'application/json',
            'Authorization': f'Bearer {token}'
        }


def ChatDellAI(temperature=0, model=None):
    """
    Create and return a ChatOpenAI client for Dell AIA.

    Args:
        temperature: Sampling temperature (default: 0)
        model: Model name to use (default: from AI_MODEL env var or 'llama-3-3-70b-instruct')
        Available models:
        - florence-2-large-ft
        - llama-3-2-3b-instruct
        - llama-3-3-70b-instruct
        - pixtral-12b-2409
        - detr
        - gemma-3-27b-it
        - mistral-small-3-1-24b-instruct-2503
        - gpt-oss-20b
        - gpt-oss-120b
        - nomic-embed-text-v1-5
        - nomic-embed-text-v1
        - granite-embedding-278m-multilingual
        - ms-marco-minilm-l12-v2
        - embeddinggemma-300m
        - granite-embedding-reranker-english-r2
        - multilingual-e5-large-instruct
        - mmarco-mminilmv2-l12-h384-v1
        - llama-guard-3-8b
        - whisper-large-v3-turbo
        - gemma-4-e4b-it
        - finetuned-gemma-4-e4b-it
        - laya
        - shieldstral-1-0-3b
        - ctxl-rerank-ml-6b
        - nomic-embed-vision-v1-5
        - search-model-multi
    """
    global token, headers, aia_base_url

    if model is None:
        model = "llama-3-3-70b-instruct"

    client = ChatOpenAI(
        base_url=aia_base_url,
        api_key=token,
        model=model,
        temperature=temperature,
        default_headers=headers,
        http_client=httpx.Client(verify=certifi.where())
    )
    return client


def DellAIEmbeddings(model=None, show_progress_bar=False, chunk_size=32, retry_min_seconds=10):
    """
    Create and return an OpenAIEmbeddings client for Dell AIA.

    Args:
        model: Model name to use (default: from AI_MODEL env var or 'nomic-embed-text-v1-5')
        Available embedding models:
        - nomic-embed-text-v1-5
        - nomic-embed-text-v1
        - granite-embedding-278m-multilingual
        - embeddinggemma-300m
        - multilingual-e5-large-instruct
    """
    global token, headers, aia_base_url

    if model is None:
        model = "nomic-embed-text-v1-5"

    client = OpenAIEmbeddings(
        base_url=aia_base_url,
        api_key=token,
        model=model,
        default_headers=headers,
        show_progress_bar=show_progress_bar,
        chunk_size=chunk_size,
        retry_min_seconds=retry_min_seconds,
        http_client=httpx.Client(verify=certifi.where())
    )
    return client


# Initialize on module import
_initialize()
