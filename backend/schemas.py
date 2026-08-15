from pydantic import BaseModel


class MotorCreate(BaseModel):
    numero_serie: str
    modelo: str
    fabricante: str
    potencia_cv: float


class MotorRead(MotorCreate):
    id: int

    class Config:
        from_attributes = True