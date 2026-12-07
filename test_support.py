import csv, tempfile, unittest
from pathlib import Path
from support import draft, process, validate, RULES

class Tests(unittest.TestCase):
    def test_pilot(self):
        expected={'M004':'stop_messages','M058':'stop_messages','M010':'course_access','M080':'course_access','M085':'payment_failed','M017':'payment_failed','M012':'refund_request','M114':'refund_request','M038':'certificate_not_received','M013':'certificate_not_received','M026':'certificate_not_received','M006':'login_issue','M144':'course_access','M021':'price_question','M022':'job_guarantee_question'}
        with open('input.csv',encoding='utf-8') as f:
            for r in csv.DictReader(f):
                if r['message_id'] in expected:
                    with self.subTest(id=r['message_id']): self.assertEqual(draft(r['message'])['intent'],expected[r['message_id']])
    def test_payment(self):
        for m in ['payment pending amount deducted','payment failed but money not debited','payment failed']:
            self.assertNotIn('5-7',draft(m)['drafted_reply']); self.assertTrue(draft(m)['needs_review'])
        self.assertIn('5-7 working days',draft('payment failed money debited')['drafted_reply'])
    def test_refund(self):
        for days,pct,eligible in [(7,29.9,True),(7,30,False),(8,0,False),(1,30.1,False)]:
            r=draft(f'refund bought {days} days ago watched {pct}%'); self.assertEqual('meet the full refund conditions' in r['drafted_reply'],eligible); self.assertFalse(r['needs_review'])
        self.assertTrue(draft('refund bought yesterday')['needs_review'])
    def test_stop(self):
        r=draft('Bhai refund chahiye but mat bhejo message'); self.assertEqual(r['intent'],'stop_messages'); self.assertEqual(r['drafted_reply'],'Aapko messages se unsubscribe kar diya gaya hai.')
        self.assertNotEqual(draft('do not unsubscribe me')['intent'],'stop_messages')
    def test_certificate(self):
        self.assertTrue(draft('completed course certificate missing')['needs_review']); self.assertIn('48 hours',draft('certificate name correction')['drafted_reply']); self.assertIn('24 hours',draft('test pass kiya certificate kab milega')['drafted_reply'])
    def test_price(self):
        for m,t in [('price Data Analytics Pro','1,499'),('price spoken english','249'),('discount code','No discount'),('EMI option','not available')]: self.assertIn(t,draft(m)['drafted_reply'])
    def test_missing_conflict(self):
        for m in ['', 'hello', 'refund and login issue']: self.assertTrue(draft(m)['needs_review']); self.assertEqual(draft(m)['intent'],'')
    def test_dataset(self):
        with tempfile.TemporaryDirectory() as d:
            rows=process('input.csv',Path(d)/'out.csv')
        with open('input.csv',encoding='utf-8') as f: original=list(csv.DictReader(f))
        self.assertEqual(len(rows),200); self.assertEqual([{k:r[k] for k in original[0]} for r in rows],original)
        self.assertEqual(len({r['message_id'] for r in rows}),200)
        for r in rows:
            self.assertIn(r['intent'],set(RULES)|{'stop_messages'}); self.assertTrue(validate(r)); self.assertEqual(r['needs_review'],r['resolution_status']!='ready')
        self.assertEqual(sum(r['duplicate_text'] for r in rows),sum(sum(x['message']==r['message'] for x in original)>1 for r in original))
    def test_bad_metadata(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'in.csv'; p.write_text('message_id,received_at,message\nX,bad,\nX,bad,STOP\n'); rows=process(p,Path(d)/'out.csv'); self.assertTrue(all(r['needs_review'] for r in rows))
    def test_qa_regressions(self):
        self.assertEqual(draft('job after certificate course')['intent'],'job_guarantee_question')
        self.assertNotIn('5-7',draft("payment failed but money wasn't debited")['drafted_reply'])
        self.assertIn('48 hours',draft('certificate name is wrong')['drafted_reply'])
        self.assertIn('EMI',draft('discount and EMI')['drafted_reply'])
        self.assertEqual(draft('opt out')['intent'],'stop_messages')
        self.assertTrue(draft('refund bought 2 days ago have not watched 40%')['needs_review'])
        self.assertIn('UPI transaction ID',draft('UPI se pay kiya amount deducted access nahi mila')['drafted_reply'])
        self.assertNotIn('lesson 4',draft('audio missing in lesson 9')['drafted_reply'])
        self.assertNotIn('share any error',draft('cannot login says user not found')['drafted_reply'])

    def test_validator(self):
        for t in ['word '*60,'hello 😀','instant refund']:
            self.assertFalse(validate(dict(drafted_reply=t,intent='refund_request',resolution_status='ready')))

if __name__=='__main__': unittest.main()
