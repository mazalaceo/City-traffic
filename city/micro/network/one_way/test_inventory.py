"""Inventory scope and working-day rules; no external files needed."""
from inventory import relevant,at_eight


def test_conditional_and_vehicle_tags_are_not_lost():
    for key in ['oneway:conditional','restriction:conditional','bus:lanes:forward','motor_vehicle','maxspeed:hgv','maxheight','maxweight:signed','horse','trolleybus','opening_hours','except']:
        assert relevant(key)
    assert not relevant('name') and not relevant('surface')


def test_working_day_eight_is_not_weekend_service():
    assert at_eight('interval:conditional','30 @ (Sa-Su 06:20-22:02)')=='no'
    assert at_eight('restriction:conditional','only_straight_on @ (Mo-Su 08:00-20:00)').startswith('yes')
    assert at_eight('oneway:conditional','yes @ (06:00-23:00); -1 @ (23:01-05:59)').startswith('yes')
    assert at_eight('opening_hours','10:00-18:00')=='UNKNOWN'
