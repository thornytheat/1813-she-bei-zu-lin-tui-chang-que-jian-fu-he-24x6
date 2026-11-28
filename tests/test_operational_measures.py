from returnrental.accessory_signals.derivations import return_derive,return_scaled_inputs
from returnrental.recount_dispatch.service import return_demand_and_limits

import pytest

return_READINGS = (6.5, 8.0, 23.5, 15.5)


def test_identity_gap_at_working_midpoint():
    return_actual = return_derive(return_READINGS)[4]
    assert return_actual == pytest.approx(0.25)
    assert return_scaled_inputs(return_READINGS)[0] == pytest.approx(0.5)
    assert return_derive(return_READINGS)[0] == pytest.approx(0.5)

def test_open_container_at_working_midpoint():
    return_actual = return_derive(return_READINGS)[5]
    assert return_actual == pytest.approx(0.25)
    assert return_scaled_inputs(return_READINGS)[1] == pytest.approx(0.5)
    assert return_derive(return_READINGS)[1] == pytest.approx(0.5)

def test_hire_exposure_at_working_midpoint():
    return_actual = return_derive(return_READINGS)[6]
    assert return_actual == pytest.approx(0.5)
    assert return_scaled_inputs(return_READINGS)[2] == pytest.approx(0.5)
    assert return_derive(return_READINGS)[2] == pytest.approx(0.5)

def test_late_return_pressure_at_working_midpoint():
    return_actual = return_derive(return_READINGS)[7]
    assert return_actual == pytest.approx(0.25)
    assert return_scaled_inputs(return_READINGS)[3] == pytest.approx(0.5)
    assert return_derive(return_READINGS)[3] == pytest.approx(0.5)


def test_recount_dispatch_independent_dimension_capacity():
    return_required, return_minutes, threshold, return_rank, return_flags = return_demand_and_limits(return_READINGS,11.,(4.,16.))
    assert return_required == pytest.approx(13.0)
    assert return_minutes == 52
    assert return_required > 0 and return_minutes > 0
    assert not return_flags and return_rank > 0

def test_accessory_signals_source_boundaries():
    return_floor, return_ceiling = (0.0, 0.0, 2.0, 0.0), (13.0, 16.0, 45.0, 31.0)
    assert return_scaled_inputs(return_floor) == (0.,0.,0.,0.)
    assert return_scaled_inputs(return_ceiling) == (1.,1.,1.,1.)
    assert len(return_derive(return_floor)) == len(return_derive(return_ceiling)) == 8
