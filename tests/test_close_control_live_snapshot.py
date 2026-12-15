from pathlib import Path
import ast,sys,json,time,threading,datetime as dt,re,tempfile,unittest,socket
from unittest.mock import Mock,patch
from types import SimpleNamespace as NS
root=Path(__file__).resolve().parents[1]
from types import ModuleType
cb=ModuleType("official_callback_diagnostics")
cb._CACHE={}
cb._LOCK=threading.Lock()
cb._fetch=Mock(side_effect=AssertionError("callback network forbidden"))
cb.annotate_records=Mock()
src=ast.parse((root/"app.py").read_text(encoding="utf-8-sig"))
selected=[n for n in src.body if (isinstance(n,ast.FunctionDef) and (n.name.startswith('_close_control_live_') or n.name=='_mossoro_adhesion_status')) or (isinstance(n,ast.Assign) and any(isinstance(k,ast.Name) and k.id.startswith('_CLOSE_CONTROL_') for k in n.targets))]
code=compile(ast.Module(body=selected,type_ignores=[]),'live-snapshot','exec')
day=dt.date.today()
def make(root):
 ns={'ROOT':root,'threading':threading,'time':time,'dt':dt,'re':re,'json':json,'PROFILES':{},'TOA_CONTEXT':Mock()}
 exec(code,ns);return ns
def write(path,data):
 path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(data),encoding='utf-8')
class LiveSnapshot(unittest.TestCase):
 def setUp(self):
  module_patch=patch.dict(sys.modules,{"official_callback_diagnostics":cb});module_patch.start();self.addCleanup(module_patch.stop)
  self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
  self.root=Path(self.temp.name)/'Imperium'/'Panel';self.root.mkdir(parents=True)
  self.ns=make(self.root);self.worker=self.ns['_close_control_live_worker'];self.watch=self.ns['_close_control_live_watch'];self.snapshot=self.ns['_close_control_live_snapshot']
  self.row={'contract':'412000001','os':'2620000001','id_os':12345,'activity_id':'12345','status':'em_execucao','next':time.time()+300,'window':'12:00 - 15:00','service':'ADESAO - ASSINATURA','private_payload':{'serial':'secret'}}
  self.base=self.root.parent.parent/'RecifeAutoClose-20261209'
  self.state={'profile':'recife','day':str(day),'enabled':True,'running':True,'heartbeat':dt.datetime.now().astimezone().isoformat(),'watch':[self.row],'issues':[]}
  write(self.base/'public-status.json',self.state);write(self.base/'enabled.json',{'enabled':True})
  self.profile=NS(key='recife',close_report=Mock(),cache_lock=threading.RLock(),order_cache={},cache_date=None)
  self.profile.close_report.public_state.return_value={'ok':True,'date':str(day),'records':[{'contract':'412000001','num_os':'2620000001','id_os':12345,'state':'confirmed','close_code':'409','payload':'secret','transport':'official_http'}]}
  import copy
  self.profile.close_report.public_state.side_effect=lambda day:copy.deepcopy(self.profile.close_report.public_state.return_value)
  self.profile.close_report.list.return_value=[]
  self.ns['PROFILES']['recife']=self.profile
 def test_watch_and_legacy_enable_file(self):
  self.assertTrue(self.worker('recife',day)['enabled'])
  rows,available=self.watch(day,None);self.assertEqual(available,['adesao']);self.assertEqual(rows[0]['status'],'em_execucao');self.assertNotIn('private_payload',rows[0])
 def test_wrong_profile_date_and_stale(self):
  p=self.base/'public-status.json'
  for change in ({'profile':'natal'},{'day':str(day-dt.timedelta(days=1))}):
   write(p,{**self.state,**change});self.assertEqual(self.watch(day,None),([],[]));self.assertTrue(self.worker('recife',day)['stale'])
  write(p,self.state)
  import os
  os.utime(p,(time.time()-721,time.time()-721));self.assertEqual(self.watch(day,None),([],[]))
 def test_conflicting_watch_identity(self):
  write(self.root/'config/recife_desc_watch.json',{'profile':'recife','date':str(day),'orders':{'x':{**self.row,'id_os':999}}})
  rows,available=self.watch(day,None);self.assertEqual(len(rows),1);self.assertEqual(rows[0]['status'],'conferir');self.assertEqual(len(available),2)
 def test_invalid_identity(self):
  write(self.base/'public-status.json',{**self.state,'watch':[{**self.row,'id_os':0},{**self.row,'activity_id':''},{**self.row,'status':'unknown'}]})
  self.assertFalse(self.watch(day,None)[0])

 def test_live_snapshot_read_only_and_cache(self):
  with patch.object(cb,'_CACHE',{}),patch.object(cb,'_fetch',side_effect=AssertionError('network')):
   a=self.snapshot(self.profile,day);b=self.snapshot(self.profile,day)
  self.assertIs(a,b);self.assertEqual(a['profile'],'recife');self.assertTrue(a['read_only']);self.assertEqual(a['live_version'],1);self.assertEqual(a['date'],str(day));self.assertNotIn('payload',a['records'][0]);self.assertEqual(len(a['watch']),1)
  self.profile.close_report.public_state.assert_called_once()
 def test_historical_rejected(self):
  with self.assertRaises(ValueError):self.snapshot(self.profile,day-dt.timedelta(days=1))
 def test_other_city_no_queue(self):
  p=NS(key='natal',close_report=self.profile.close_report);j=self.snapshot(p,day)
  self.assertEqual(j['watch'],[]);self.assertEqual(j['watch_sources'],[]);self.assertIsNone(j['automation'])
 def test_mossoro_only_existing_cache(self):
  p=NS(key='mossoro',close_report=self.profile.close_report,cache_lock=threading.RLock(),order_cache={1:object()},cache_date=day)
  self.ns['TOA_CONTEXT'].enrich.return_value=[{'id_os':1,'num_os':'2670000001','contract':'1000001','status':'EM CAMPO','private':'secret'},{'status':'CONCLUIDA'}]
  j=self.snapshot(p,day);self.assertTrue(j['field_available']);self.assertEqual(len(j['field_orders']),1);self.assertTrue(j['field_orders'][0]['cached_field']);self.assertNotIn('private',j['field_orders'][0])
 def test_cache_without_callback_network(self):
  p=NS(key='natal',close_report=self.profile.close_report)
  self.ns['PROFILES']['natal']=p
  with patch.object(cb,'_CACHE',{day:(time.monotonic(),[{'num_os':'n'}])}),patch.object(cb,'annotate_records',side_effect=lambda records,a,b:records),patch.object(cb,'_fetch',side_effect=AssertionError('network')):
   a=self.snapshot(self.profile,day);b=self.snapshot(p,day)
   self.assertTrue(a['callbacks_cached'] and b['callbacks_cached'])
   self.assertEqual(self.profile.close_report.list.call_count,6)
