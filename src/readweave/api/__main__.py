"""Allow running with: python -m readweave.api"""

import uvicorn

if __name__ == "__main__":
    uvicorn.run("readweave.api.app:app", host="127.0.0.1", port=8000, reload=True)
