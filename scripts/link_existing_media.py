"""Link your existing media to the included indexes by SHA-256; no AI/API calls."""
import argparse,hashlib,os,shutil,sqlite3
from pathlib import Path

def digest(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('media_folder',type=Path)
    parser.add_argument('--check-only',action='store_true',help='Verify matches without creating any files')
    args=parser.parse_args();root=Path(__file__).resolve().parents[1]
    if not args.media_folder.is_dir():parser.error('Media folder does not exist')
    extensions={'.mp4','.mov','.m4v','.webm','.avi','.mkv','.mp3','.wav','.m4a','.aac','.flac','.ogg','.jpg','.jpeg','.png','.webp','.gif','.heic','.avif','.tiff','.bmp'}
    files={}
    for path in args.media_folder.rglob('*'):
        if path.is_file() and path.suffix.lower() in extensions:files.setdefault(digest(path),path)
    missing=0
    for directory in (root/'data/citation-index',):
        database=directory/'evidence.sqlite3'
        if not database.exists():continue
        with sqlite3.connect('file:'+str(database)+'?mode=ro',uri=True) as db:rows=db.execute('SELECT filename,sha256 FROM sources').fetchall()
        matched=0;linked=0
        for filename,sha in rows:
            if Path(filename).name!=filename:raise ValueError('Unsafe filename in index')
            original=files.get(sha);target=directory/'media'/filename
            if target.exists():
                if digest(target)!=sha:raise ValueError('Existing target has different bytes; refusing to overwrite '+filename)
                matched+=1;continue
            if original is None:missing+=1;print('Missing media SHA:',sha);continue
            matched+=1
            if not args.check_only:
                target.parent.mkdir(parents=True,exist_ok=True)
                try:os.link(original,target)
                except OSError:shutil.copy2(original,target)
                linked+=1
        print(directory.relative_to(root),str(matched)+'/'+str(len(rows))+' matched; '+str(linked)+' linked')
    if missing:raise SystemExit('Some media were not found. RAG text remains inspectable, but those originals cannot be played.')
    print('Complete. No transcription, model processing or embedding recomputation was needed.')

if __name__=='__main__':main()
