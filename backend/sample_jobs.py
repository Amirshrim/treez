"""Fills an empty database with two moments from the owners' calls, so Dave's list has something to show at the first start."""

import json
import time
from pathlib import Path

import storage
from checklist import Checklist


def add_sample_jobs():
    if storage.sent_requests():
        return
    for job in json.loads(Path(__file__).with_name("sample_jobs.json").read_text()):
        code = storage.add_request(**job["customer"], subject="tree")
        checklist = Checklist("tree")
        for detail in job["filmed"]:
            checklist.save(**detail)
        number = storage.request_by_code(code)["id"]
        score = int(checklist.score() + 0.5)
        storage.update_request(number, found=checklist.found, answers=checklist.answers(), score=score, sent_at=time.time())
