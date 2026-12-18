from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import ServiceRecord, Vehicle
from app.schemas import ServiceRecordIn, ServiceRecordOut, VehicleHealth, VehicleIn, VehicleOut
from app.services.health import health_for

router = APIRouter(prefix="/api/vehicles", tags=["vehicles"])


def get_vehicle_or_404(db: Session, vehicle_id: int) -> Vehicle:
    v = db.get(Vehicle, vehicle_id)
    if v is None:
        raise HTTPException(404, "Vehicle not found")
    return v


@router.get("", response_model=list[VehicleOut])
def list_vehicles(db: Session = Depends(get_db)):
    return db.scalars(select(Vehicle).order_by(Vehicle.id)).all()


@router.post("", response_model=VehicleOut, status_code=201)
def create_vehicle(body: VehicleIn, db: Session = Depends(get_db)):
    v = Vehicle(**body.model_dump())
    db.add(v)
    db.commit()
    return v


@router.get("/{vehicle_id}", response_model=VehicleOut)
def get_vehicle(vehicle_id: int, db: Session = Depends(get_db)):
    return get_vehicle_or_404(db, vehicle_id)


@router.put("/{vehicle_id}", response_model=VehicleOut)
def update_vehicle(vehicle_id: int, body: VehicleIn, db: Session = Depends(get_db)):
    v = get_vehicle_or_404(db, vehicle_id)
    for k, val in body.model_dump().items():
        setattr(v, k, val)
    db.commit()
    return v


@router.delete("/{vehicle_id}", status_code=204)
def delete_vehicle(vehicle_id: int, db: Session = Depends(get_db)):
    db.delete(get_vehicle_or_404(db, vehicle_id))
    db.commit()
    return Response(status_code=204)


@router.get("/{vehicle_id}/health", response_model=VehicleHealth)
def vehicle_health(vehicle_id: int, db: Session = Depends(get_db)):
    return health_for(get_vehicle_or_404(db, vehicle_id))


@router.get("/{vehicle_id}/services", response_model=list[ServiceRecordOut])
def list_services(vehicle_id: int, db: Session = Depends(get_db)):
    return get_vehicle_or_404(db, vehicle_id).services


@router.post("/{vehicle_id}/services", response_model=ServiceRecordOut, status_code=201)
def add_service(vehicle_id: int, body: ServiceRecordIn, db: Session = Depends(get_db)):
    v = get_vehicle_or_404(db, vehicle_id)
    rec = ServiceRecord(vehicle_id=v.id, **body.model_dump())
    db.add(rec)
    if body.odometer_km > v.odometer_km:
        v.odometer_km = body.odometer_km
    db.commit()
    return rec


@router.delete("/{vehicle_id}/services/{service_id}", status_code=204)
def delete_service(vehicle_id: int, service_id: int, db: Session = Depends(get_db)):
    rec = db.get(ServiceRecord, service_id)
    if rec is None or rec.vehicle_id != vehicle_id:
        raise HTTPException(404, "Service record not found")
    db.delete(rec)
    db.commit()
    return Response(status_code=204)
