"""
routers/preferences.py —— 學生口味偏好（註冊小問卷 / 人像頁「口味偏好」）。要用學生帳號登入，只能看和改自己的。

  GET    /preferences   目前的偏好（沒填過 is_set = false）
  PUT    /preferences   整份覆蓋（欄位都選填；送空的 = 清空各項）
  DELETE /preferences   刪掉偏好，推薦回到只看點餐紀錄

偏好怎麼影響推薦：見 app/preferences.py 最上面的說明和 app/recommend.py。
"""

from fastapi import APIRouter, Depends
from sqlmodel import Session

from app import preferences
from app.auth import current_student
from app.database import get_session
from app.models import Account, PreferenceRead, PreferenceWrite

router = APIRouter(prefix="/preferences", tags=["口味偏好 Preferences"])


@router.get("", response_model=PreferenceRead)
def get_preferences(account: Account = Depends(current_student), session: Session = Depends(get_session)):
    return preferences.to_read(preferences.get_row(session, account.id))


@router.put("", response_model=PreferenceRead)
def put_preferences(
    data: PreferenceWrite,
    account: Account = Depends(current_student),
    session: Session = Depends(get_session),
):
    """儲存偏好。類別建議從 GET /categories 選；預算 under80 / 80_120 / 120_180 / over180；
    走路分鐘 5 / 10 / 15；飲食限制 no_spicy / vegetarian / no_beef / no_seafood。"""
    return preferences.to_read(preferences.save(session, account.id, data))


@router.delete("", status_code=204)
def delete_preferences(account: Account = Depends(current_student), session: Session = Depends(get_session)):
    preferences.clear(session, account.id)
