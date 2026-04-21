"""
ML Model Router
GET /api/model/metrics   – return training metrics + feature importance
GET /api/model/predict   – single-segment prediction for debugging
"""
from fastapi import APIRouter, Query
from models.schemas import ModelMetrics
from state import app_state

router = APIRouter()


@router.get("/metrics", response_model=ModelMetrics)
async def get_model_metrics():
    """Return ML model training metrics and feature importance."""
    raw = app_state.ml_predictor.get_metrics()
    return ModelMetrics(
        model_name=raw.get("model_name", "GradientBoostingRegressor"),
        mae=raw.get("mae", 0.0),
        rmse=raw.get("rmse", 0.0),
        r2=raw.get("r2", 0.0),
        training_samples=raw.get("training_samples", 0),
        validation_samples=raw.get("validation_samples", 0),
        feature_importance=raw.get("feature_importance", {}),
        baseline_mae=raw.get("baseline_mae", 0.0),
        improvement_over_baseline_pct=raw.get("improvement_over_baseline_pct", 0.0),
    )


@router.get("/predict")
async def predict_segment(
    segment_id: int = Query(101, description="Road segment ID"),
    hour: int = Query(17, description="Hour of day (0-23)"),
    day_of_week: int = Query(2, description="Day of week (0=Mon)"),
    historical_speed: float = Query(18.0, description="Historical avg speed mph"),
    borough: int = Query(0, description="0=Manhattan, 1=Brooklyn, 2=Queens, 3=Bronx"),
):
    """Single segment congestion prediction endpoint."""
    result = app_state.ml_predictor.predict_congestion(
        segment_id=segment_id,
        hour=hour,
        day_of_week=day_of_week,
        historical_speed=historical_speed,
        borough=borough,
    )
    return {
        "input": {
            "segment_id": segment_id,
            "hour": hour,
            "day_of_week": day_of_week,
            "historical_speed_mph": historical_speed,
            "borough": borough,
        },
        "prediction": result,
    }
