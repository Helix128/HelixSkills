/* Generated from fixture.json; verified byte-semantically by verify. */
window.AVAILABILITY_FIXTURE = {
  "fixture_id": "repair-bench-slots-v1",
  "title": "Community repair bench — availability",
  "locale": "en-CH",
  "timezone": "Europe/Zurich",
  "days": [
    {
      "date": "2027-01-11",
      "label": "Mon 11 Jan"
    },
    {
      "date": "2027-01-12",
      "label": "Tue 12 Jan"
    }
  ],
  "slots": [
    {
      "slot_id": "mon-0900-brake",
      "date": "2027-01-11",
      "time": "09:00",
      "duration_minutes": 45,
      "service": "Brake inspection",
      "bench": "Bench A",
      "availability": "available",
      "reason": null
    },
    {
      "slot_id": "mon-1000-gear",
      "date": "2027-01-11",
      "time": "10:00",
      "duration_minutes": 45,
      "service": "Gear adjustment",
      "bench": "Bench B",
      "availability": "unavailable",
      "reason": "Booked"
    },
    {
      "slot_id": "mon-1100-wheel",
      "date": "2027-01-11",
      "time": "11:00",
      "duration_minutes": 45,
      "service": "Wheel trueing",
      "bench": "Bench A",
      "availability": "available",
      "reason": null
    },
    {
      "slot_id": "tue-0900-gear",
      "date": "2027-01-12",
      "time": "09:00",
      "duration_minutes": 45,
      "service": "Gear adjustment",
      "bench": "Bench B",
      "availability": "available",
      "reason": null
    },
    {
      "slot_id": "tue-1000-brake",
      "date": "2027-01-12",
      "time": "10:00",
      "duration_minutes": 45,
      "service": "Brake inspection",
      "bench": "Bench A",
      "availability": "available",
      "reason": null
    },
    {
      "slot_id": "tue-1100-wheel",
      "date": "2027-01-12",
      "time": "11:00",
      "duration_minutes": 45,
      "service": "Wheel trueing",
      "bench": "Bench A",
      "availability": "unavailable",
      "reason": "Volunteer unavailable"
    }
  ]
};
