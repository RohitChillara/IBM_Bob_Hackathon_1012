def main() -> None:
    import uvicorn
    uvicorn.run(
        "ibm_bob_hackathon_1012.main:app",
        host="127.0.0.1",
        port=8000,
        reload=True,
    )
