import pytest
from backend.app.sqlserver import SQLServerRepository

class Connection:
    def __init__(self,name):
        self.name=name
        self.closed=False
        self.committed=False
        self.rolled_back=False
        self.calls=[]
    def cursor(self):return self
    def execute(self,sql,*params):
        self.calls.append((sql,params))
        return self
    def fetchone(self):
        return (self.name,) if self.calls[-1][0]=="SELECT DB_NAME()" else (2,)
    def commit(self):self.committed=True
    def rollback(self):self.rolled_back=True
    def close(self):self.closed=True

def test_refuses_ems_database_before_application_queries():
    c=Connection("SanderFactoryEMS")
    with pytest.raises(RuntimeError,match="outside SanderLPR"):
        SQLServerRepository(lambda:c).readiness()
    assert c.calls==[("SELECT DB_NAME()",())]
    assert c.rolled_back and c.closed and not c.committed

def test_schema_readiness_transaction():
    c=Connection("SanderLPR")
    assert SQLServerRepository(lambda:c).readiness()=={"schema_version":2,"ready":True}
    assert c.committed and c.closed and not c.rolled_back
