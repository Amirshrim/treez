"""Fills an empty database with two moments from the owners' calls, so the first company's list has something to show at the first start."""

import json
import time
from pathlib import Path

import storage
from businesses import FIRST
from checklist import Checklist
from height import height_detail


def add_sample_jobs():
    if storage.sent_requests(FIRST):
        return
    for job in json.loads(Path(__file__).with_name("sample_jobs.json").read_text()):
        storage.add_customer(**job["customer"])
        code = storage.add_request(job["customer"]["email"], FIRST)
        checklist = Checklist()
        for detail in job["filmed"]:
            checklist.save(**detail)
        if "feet" in job:
            checklist.found["size"] = height_detail(*job["feet"])
        number = storage.request_by_code(code)["id"]
        score = int(checklist.score() + 0.5)
        storage.update_request(number, found=checklist.found, answers=checklist.answers(), score=score, sent_at=time.time())
