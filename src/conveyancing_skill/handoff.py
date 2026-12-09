"""Export workflow actions for a human-controlled case-system import."""
import csv
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from .engine import LegalReviewRequired


def write_new_text(path, write, *, encoding='utf-8'):
    """Publish one fully written file, without replacing an existing destination."""
    path = Path(path)
    temporary = None
    try:
        with NamedTemporaryFile(mode='w', prefix='.draft-', dir=path.parent, encoding=encoding,
                                newline='', delete=False) as stream:
            temporary = Path(stream.name)
            write(stream)
            stream.flush()
            os.fsync(stream.fileno())
        os.link(temporary, path)
    except FileExistsError as exc:
        raise LegalReviewRequired('Destination already exists; choose a new file') from exc
    except OSError as exc:
        raise LegalReviewRequired('Unable to publish a complete new file in the selected folder') from exc
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def export_actions(workflow, destination):
    if not isinstance(workflow,dict) or not isinstance(workflow.get('stages'),list):
        raise LegalReviewRequired('Expected a workflow object with stages')
    rows=[]
    for stage in workflow['stages']:
        if not isinstance(stage,dict) or not isinstance(stage.get('work_record'),dict):
            raise LegalReviewRequired('Stage missing work_record')
        actions=stage['work_record'].get('open_actions',[])
        if not isinstance(actions,list): raise LegalReviewRequired('open_actions must be a list')
        for index,action in enumerate(actions,1):
            if not isinstance(action,dict): raise LegalReviewRequired('Action must be an object')
            rows.append([stage.get('id',''),str(index),stage.get('title',''),action.get('action',''),
                         action.get('status','outstanding'),action.get('owner'),action.get('due_date')])
    def safe(value):
        text='' if value is None else str(value)
        return "'"+text if text.lstrip().startswith(('=','+','-','@')) or text.startswith(('\t','\r','\n')) else text
    path=Path(destination)
    def write(stream):
        writer=csv.writer(stream)
        writer.writerow(['stage_id','action_number','stage_title','action','status','owner','due_date'])
        writer.writerows([[safe(x) for x in row] for row in rows])
    write_new_text(path, write, encoding='utf-8-sig')
    return {'output':str(path),'rows':len(rows),'status':'EXPORTED_FOR_HUMAN_REVIEW','note':'Local CSV only; no case system has been updated. Confirm field mapping and use approved matter storage.'}
