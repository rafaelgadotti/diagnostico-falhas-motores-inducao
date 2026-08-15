from fastapi import Depends, FastAPI
from sqlalchemy.orm import Session

import models
from database import get_db
from schemas import MotorCreate, MotorRead

app = FastAPI()


@app.get("/")
def status():
    return {"status": "ok"}


@app.post("/motores", response_model=MotorRead)
def criar_motor(motor: MotorCreate, db: Session = Depends(get_db)):
    novo_motor = models.Motor(**motor.model_dump())
    db.add(novo_motor)
    db.commit()
    db.refresh(novo_motor)
    return novo_motor