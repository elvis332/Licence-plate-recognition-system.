import numpy as np
import pytest
from backend.app.devices.vehicle_detector import decode_rows

def test_model_contract_and_vehicle_filter():
    rows=np.array([[[.1,.2,.3,.4,.9,2],[.3,.2,.5,.4,.3,2],[.2,.2,.4,.5,.99,0]]])
    assert decode_rows(rows,{2})==[(.1,.2,.3,.4)]

@pytest.mark.parametrize("rows",[
    np.zeros((1,84,8400)),
    [[0,0,2,1,.9,2]],
    [[0,0,1,1,float("nan"),2]],
    [[0,0,1,1,.9,2.5]],
])
def test_invalid_output_fails_closed(rows):
    with pytest.raises(ValueError):
        decode_rows(rows,{2})
