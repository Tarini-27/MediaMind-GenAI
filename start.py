"""Run the agent API on localhost."""
import argparse
import os
from pathlib import Path
import sys
import uvicorn

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--port',type=int,default=8765)
    parser.add_argument('--host',default='127.0.0.1')
    args=parser.parse_args()
    root=Path(__file__).resolve().parent
    sys.path.insert(0,str(root/'src'))
    from dotenv import load_dotenv
    load_dotenv(root/'.env',override=False)
    os.environ.setdefault('HF_HOME',str(root/'data'/'models'))
    uvicorn.run('mediamind.api.app:api',host=args.host,port=args.port,log_level='warning',access_log=False)
