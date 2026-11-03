import importlib.util, json, tempfile, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('account_service',ROOT/'Tools/Network/account_service.py');accounts=importlib.util.module_from_spec(spec);spec.loader.exec_module(accounts)

class AccountTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name);self.store=accounts.AccountStore(self.root,self.root/'Tickets')
    def tearDown(self):self.temp.cleanup()
    def test_password_is_salted_and_never_stored(self):
        password='a long test password 777';self.store.register('Alice',password);self.store.register('Bob',password)
        self.assertEqual(self.store.authenticate('ALICE',password),'alice')
        with self.store.connect() as db:rows=db.execute('SELECT salt,verifier FROM accounts').fetchall()
        self.assertNotEqual(rows[0][0],rows[1][0]);self.assertNotEqual(rows[0][1],rows[1][1]);self.assertNotIn(password.encode(),self.store.database.read_bytes())
    def test_duplicate_and_invalid_names_rejected(self):
        self.store.register('Alice','a long password for test')
        for name in ('ALICE','../Alice','<script>','xy','a'*25):
            with self.assertRaises(accounts.AccountError):self.store.register(name,'a long password for test')
    def test_invalid_credentials_do_not_issue_tickets(self):
        self.store.register('Alice','a long password for test')
        for name in ('alice','nobody'):
            with self.assertRaisesRegex(accounts.AccountError,'Nome ou senha incorretos'):self.store.authenticate(name,'a wrong password for test')
        self.assertEqual(list(self.store.tickets.glob('*.json')),[])
    def test_ticket_is_random_expiring_and_scoped_to_account(self):
        now=1800000000;self.store.clock=lambda:now
        issued=self.store.issue_ticket('alice');other=self.store.issue_ticket('alice');a=issued['ticket']
        self.assertNotEqual(a,other['ticket']);self.assertRegex(a,r'^[a-f0-9]{64}$');self.assertEqual(issued['expires_at'],now+120)
        self.assertNotEqual(issued['session_key'],issued['proof']);self.assertNotEqual(issued['session_key'],other['session_key'])
        self.assertEqual(json.loads((self.store.tickets/(a+'.json')).read_text()),{'name':'alice','expires_at':now+120,'key':issued['session_key'],'proof':issued['proof']})
    def test_rate_limit_recovers(self):
        now=[1.];limiter=accounts.RateLimiter(limit=2,window=60,clock=lambda:now[0])
        self.assertTrue(limiter.allow('one'));self.assertTrue(limiter.allow('one'));self.assertFalse(limiter.allow('one'));self.assertTrue(limiter.allow('two'))
        now[0]+=61;self.assertTrue(limiter.allow('one'))
    def test_password_limits(self):
        for password in ('short','a'*129,None):
            with self.assertRaises(accounts.AccountError):self.store.register('alice',password)
    def test_expired_tickets_are_removed(self):
        now=[1800000000];self.store.clock=lambda:now[0];token=self.store.issue_ticket('alice')['ticket'];now[0]+=121;self.store.prune_tickets()
        self.assertFalse((self.store.tickets/(token+'.json')).exists())

if __name__=='__main__':unittest.main()
