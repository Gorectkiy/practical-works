from fastapi import FastAPI
from pydantic import BaseModel, EmailStr

app_notify = FastAPI(title="Notification Service")


class Notification(BaseModel):
    user_id: int
    email: EmailStr
    message: str


@app_notify.post("/notify/")
async def notify(notification: Notification):
    print(
        f"Sending notification to {notification.email}: {notification.message}",
        flush=True,
    )
    return {"status": "sent", "notification": notification}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app_notify, host="127.0.0.1", port=8001)
