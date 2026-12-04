import sys,time,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"integrations"/"serial_consult"))
from atlas_query_http import AtlasQueryService,REPORT_RETRY_WINDOW
from atlas_query_report import claim_job,connect_db,read_job
from atlas_query_pipeline import update_job
class ReviewTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.now=time.time()
        self.svc=AtlasQueryService(db_path=Path(tmp.name)/"jobs.sqlite3",start_worker=False,clock=lambda:self.now)
        self.addCleanup(self.svc.close)
    def job(self,city="natal",actor="user-1",state="queued",age=REPORT_RETRY_WINDOW+60,remote="12345678"):
        job,created=claim_job(city,"empreiteira",self.svc.db_path,created_by=actor,timestamp=self.now-age)
        self.assertTrue(created)
        with connect_db(self.svc.db_path) as db:
            db.execute("UPDATE query_jobs SET state=?,remote_queue_id=?,fallback_enabled=1,fallback_delay_seconds=45,fallback_due_at=? WHERE id=?",(state,remote,self.now-60,job))
        return job
    def test_old_user_and_legacy_preserved_no_reserve(self):
        ids=[self.job(),self.job("recife","",state="attachment_wait")]
        ready=self.job("fortaleza",state="ready")
        recent=self.job("mossoro",age=30)
        self.svc._hold_old_reports()
        for jid in ids:
            row=read_job(jid,self.svc.db_path)
            self.assertEqual(row["state"],"report_review")
            self.assertEqual(row["remote_queue_id"],"12345678")
            self.assertEqual(row["fallback_enabled"],0)
            self.assertIsNone(self.svc._ensure_fallback(jid))
        self.assertEqual(read_job(ready,self.svc.db_path)["state"],"ready")
        self.assertEqual(read_job(recent,self.svc.db_path)["state"],"queued")
    def test_same_id_resume_is_owned_no_submission(self):
        jid=self.job()
        self.svc._hold_old_reports()
        target="/api/atlas-query/jobs"
        self.assertEqual(self.svc.handle("POST",target,"user-2",{"resume_report_job_id":jid})[0],404)
        self.assertEqual(self.svc.handle("POST",target,"user-1",{"resume_report_job_id":jid})[0],200)
        row=read_job(jid,self.svc.db_path)
        self.assertEqual(row["remote_queue_id"],"12345678")
        self.assertEqual(row["state"],"processing")
        self.assertEqual(row["fallback_enabled"],0)
        self.assertEqual(self.svc._new_jobs,[])
        self.svc._hold_old_reports()
        self.assertEqual(read_job(jid,self.svc.db_path)["state"],"processing")
        self.now+=REPORT_RETRY_WINDOW+1
        self.svc._hold_old_reports()
        self.assertEqual(read_job(jid,self.svc.db_path)["state"],"report_review")
    def test_explicit_linked_generation_deduplicates(self):
        jid=self.job();self.svc._hold_old_reports()
        payload={"city":"natal","location":"empreiteira","retry_job_id":jid}
        status,first,_=self.svc.handle("POST","/api/atlas-query/jobs","user-1",payload)
        self.assertEqual(status,202)
        status,again,_=self.svc.handle("POST","/api/atlas-query/jobs","user-1",payload)
        self.assertEqual(status,200)
        self.assertEqual(first["job"]["id"],again["job"]["id"])
        self.assertEqual(read_job(jid,self.svc.db_path)["remote_queue_id"],"12345678")
        self.assertEqual(len(self.svc._new_jobs),1)
    def test_explicit_fresh_session_not_blocked_by_ancient_history(self):
        jid=self.job();self.svc._hold_old_reports()
        status,body,_=self.svc.handle("POST","/api/atlas-query/jobs","user-1",{"city":"natal","location":"empreiteira","fresh_session":True})
        self.assertEqual(status,202)
        self.assertNotEqual(body["job"]["id"],jid)
    def test_uncertain_without_id_stays_protected(self):
        jid=self.job(state="submission_uncertain",remote=None)
        self.svc._hold_old_reports()
        self.assertEqual(read_job(jid,self.svc.db_path)["state"],"submission_uncertain")
    def test_old_confirmed_work_cannot_reserve_before_hold(self):
        jid=self.job()
        self.assertIsNone(self.svc._ensure_fallback(jid))
if __name__=="__main__":unittest.main()
