import argparse
import json
from pathlib import Path
from .workflow import Session,return_DEFAULT_INPUT,return_DEFAULT_CLOCK
from .profile import return_BASE_CAPACITY
from .return_evidence.service import return_export_plan


def return_main(arguments=None):
    return_command = argparse.ArgumentParser(description='业务单据复演')
    return_command.add_argument('--source',type=Path,default=return_DEFAULT_INPUT)
    return_command.add_argument('--clock',type=Path,default=return_DEFAULT_CLOCK)
    return_actions = return_command.add_subparsers(dest='command',required=True)
    for name in ('evidence','rejections'):
        return_actions.add_parser(name)
    for name in ('plan','compare','export'):
        return_task = return_actions.add_parser(name)
        return_task.add_argument('--capacity',type=int,default=return_BASE_CAPACITY)
        return_task.add_argument('--unavailable',action='append',default=[])
        if name=='export':
            return_task.add_argument('destination',type=Path)
    return_detail = return_actions.add_parser('record')
    return_detail.add_argument('reference')
    return_config = return_command.parse_args(arguments)
    try:
        session = Session(return_config.source,return_config.clock)
        if return_config.command=='evidence':
            report=session.evidence()
        elif return_config.command=='rejections':
            report=session.rejection_manifest()
        elif return_config.command=='record':
            report=session.explain(return_config.reference)
        elif return_config.command=='plan':
            report=session.document(return_config.capacity,return_config.unavailable)
        elif return_config.command=='compare':
            report=session.difference(return_config.capacity,return_config.unavailable)
        else:
            key,plan,_=session.preview(return_config.capacity,return_config.unavailable)
            return_export=return_export_plan(plan,key)
            return_config.destination.write_bytes(return_export.contents)
            report={'sha256':return_export.sha256,'rows':return_export.row_count,'file':str(return_config.destination)}
    except (ValueError,KeyError,OSError) as return_error:
        return_command.exit(2,f'{return_error}\n')
    print(json.dumps(report,ensure_ascii=False,allow_nan=False,indent=2))

if __name__=='__main__':
    return_main()
