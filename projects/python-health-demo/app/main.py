from fastapi import FastAPI

app = FastAPI(title='MARVIS project')

@app.get('/health')
def health():
    return {'status': 'ok'}
