import unittest
from simulate import simulate

class ReviewTests(unittest.TestCase):
    def message(self,t,body):
        return simulate(t,dict(label="MSG_CONTACT",score=.99,
            slots=dict(content=body,target_name="阿林",msg_type="voice")))
    def test_quotation(self):
        self.assertIsNone(self.message("把“不要开门”发给阿林","要开")["queue"])
        self.assertTrue(self.message("把“不要开门”发给阿林","不要开门")["confirmation_required"])
    def test_negation(self):
        self.assertIsNone(self.message("告诉阿林别来接我","来接我")["queue"])
    def test_missing(self):
        self.assertIsNone(simulate("帮我查公交",dict(label="BUS_QUERY",score=.99,slots={}))["queue"])
    def test_multiple(self):
        self.assertIsNone(simulate("带我回家然后再打给老张",dict(label="NAV_HOME",score=.97,slots={}))["queue"])
    def test_cancel(self):
        self.assertIsNone(simulate("取消回家导航",dict(label="NAV_HOME",score=.99,slots={}))["queue"])
    def test_default(self):
        r=simulate("给小李打电话",dict(label="CALL_CONTACT",score=.95,slots={"target_name":"小李"}))
        self.assertEqual(r["slots"]["call_type"],"audio")
        self.assertTrue(r["confirmation_required"])

if __name__=="__main__":unittest.main()
