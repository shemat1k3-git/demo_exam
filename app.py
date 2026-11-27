"""Универсальный учебный интерфейс: вход + капча + user/admin."""
import hashlib, random
from pathlib import Path
import psycopg2, streamlit as st
from PIL import Image
from settings import DB, COMPANY

IMG = Path(__file__).parent / "images"
OK = [0, 1, 2, 3]  # правильный порядок фрагментов 1.png..4.png в сетке 2x2
MSG_BAD = ("Вы ввели неверный логин или пароль. "
           "Пожалуйста проверьте ещё раз введенные данные")
MSG_LOCK = "Вы заблокированы. Обратитесь к администратору"
MSG_OK = "Вы успешно авторизовались"


def sql(query, args=(), fetch=False):
    """Один вход в БД: выполнить SQL, при необходимости вернуть строки."""
    with psycopg2.connect(**DB) as conn, conn.cursor() as cur:
        cur.execute(query, args)
        rows = cur.fetchall() if fetch or cur.description else []
        conn.commit()
        return rows


def sha(password: str) -> str:
    return "sha256:" + hashlib.sha256(password.encode()).hexdigest()


def get_user(login: str):
    rows = sql(
        "SELECT login, password_hash, role, is_blocked, failed_attempts "
        "FROM public.users WHERE login=%s",
        (login,), fetch=True,
    )
    if not rows:
        return None
    r = rows[0]
    return {"login": r[0], "hash": r[1], "role": r[2], "blocked": r[3], "fails": r[4]}


def captcha_ok() -> bool:
    return st.session_state.get("ord") == OK


def captcha():
    """Капча 2x2: клик по двум фрагментам меняет их местами."""
    if "ord" not in st.session_state:
        o = OK[:]
        random.shuffle(o)
        st.session_state.ord = o if o != OK else [1, 0, 3, 2]
        st.session_state.sel = []
    if "imgs" not in st.session_state:
        st.session_state.imgs = [Image.open(IMG / f"{i}.png") for i in range(1, 5)]

    st.write("**Соберите картинку** (нажмите два фрагмента для обмена)")
    o, sel = st.session_state.ord, st.session_state.sel
    for row in range(2):
        cols = st.columns(2)
        for col in range(2):
            pos = row * 2 + col
            with cols[col]:
                st.image(st.session_state.imgs[o[pos]], use_container_width=True)
                label = ("✓ " if pos in sel else "") + f"Фрагмент {pos + 1}"
                if st.button(label, key=f"p{pos}"):
                    if pos in sel:
                        sel.remove(pos)
                    else:
                        sel.append(pos)
                        if len(sel) == 2:
                            i, j = sel
                            o[i], o[j] = o[j], o[i]
                            st.session_state.ord, st.session_state.sel = o, []
                            st.rerun()
                    st.session_state.sel = sel
                    st.rerun()
    if captcha_ok():
        st.success("Капча верна")
    else:
        st.info("Переставьте фрагменты")


def logout():
    st.session_state.clear()
    st.rerun()


def page_login():
    st.title(COMPANY)
    st.subheader("Вход в систему")
    if st.session_state.pop("flash_ok", None):
        st.success(MSG_OK)

    login = st.text_input("Логин").strip()
    password = st.text_input("Пароль", type="password")
    captcha()

    if not st.button("Войти", type="primary"):
        return
    if not login or not password:
        st.warning("Заполните логин и пароль")
        return

    try:
        u = get_user(login)
    except Exception as e:
        st.error(f"Ошибка базы данных: {e}")
        return

    if u and u["blocked"]:
        st.error(MSG_LOCK)
        return

    # Успех только при верной капче И верном пароле
    if captcha_ok() and u and u["hash"] == sha(password):
        sql("UPDATE public.users SET failed_attempts=0, is_blocked=FALSE WHERE login=%s", (login,))
        st.session_state.update(auth=True, login=u["login"], role=u["role"], flash_ok=True)
        st.session_state.pop("ord", None)
        st.rerun()
        return

    # Ошибка: для существующего незаблокированного +1 к счётчику
    if u and not u["blocked"]:
        n = u["fails"] + 1
        sql("UPDATE public.users SET failed_attempts=%s, is_blocked=%s WHERE login=%s",
            (n, n >= 3, login))
        if n >= 3:
            st.error(MSG_LOCK)
            return
    st.error(MSG_BAD)


def page_user():
    if st.session_state.pop("flash_ok", None):
        st.success(MSG_OK)
    st.title(COMPANY)
    st.success(f"Добро пожаловать, {st.session_state.login}!")
    st.write(f"Роль: **{st.session_state.role}**")
    if st.button("Выход"):
        logout()


def page_admin():
    if st.session_state.pop("flash_ok", None):
        st.success(MSG_OK)
    st.title(COMPANY)
    st.subheader(f"Админ: {st.session_state.login}")
    if st.button("Выход"):
        logout()
        return

    # Список
    try:
        rows = sql(
            "SELECT login, role, is_blocked, failed_attempts FROM public.users ORDER BY login",
            fetch=True,
        )
    except Exception as e:
        st.error(f"Ошибка БД: {e}")
        return
    for lg, role, bl, fa in rows:
        st.write(f"**{lg}** | {role} | {'заблокирован' if bl else 'активен'} | ошибок: {fa}")

    # Добавить
    st.markdown("---")
    st.subheader("Добавить пользователя")
    with st.form("add"):
        nl = st.text_input("Логин")
        np = st.text_input("Пароль (пустой = 12345)", type="password")
        nr = st.selectbox("Роль", ["user", "admin"])
        if st.form_submit_button("Добавить") and nl.strip():
            try:
                if get_user(nl.strip()):
                    st.error("Логин уже занят")
                else:
                    sql(
                        "INSERT INTO public.users(login,password_hash,role,is_blocked,failed_attempts) "
                        "VALUES(%s,%s,%s,FALSE,0)",
                        (nl.strip(), sha(np or "12345"), nr),
                    )
                    st.success("Добавлен")
                    st.rerun()
            except Exception as e:
                st.error(f"Ошибка БД: {e}")

    # Изменить / разблокировать
    st.markdown("---")
    st.subheader("Изменить пользователя")
    names = [r[0] for r in rows]
    if not names:
        return
    with st.form("edit"):
        old = st.selectbox("Пользователь", names)
        nw = st.text_input("Новый логин", value=old)
        np = st.text_input("Новый пароль (пустой — не менять)", type="password")
        nr = st.selectbox("Роль", ["user", "admin"])
        unb = st.checkbox("Снять блокировку")
        if st.form_submit_button("Сохранить"):
            nw = (nw or "").strip()
            if old == st.session_state.login:
                st.error("Свою учётную запись изменять нельзя")
            elif not nw:
                st.error("Логин не может быть пустым")
            elif nw != old and get_user(nw):
                st.error("Логин уже занят")
            else:
                try:
                    if np and unb:
                        sql("UPDATE public.users SET login=%s,password_hash=%s,role=%s,"
                            "is_blocked=FALSE,failed_attempts=0 WHERE login=%s",
                            (nw, sha(np), nr, old))
                    elif np:
                        sql("UPDATE public.users SET login=%s,password_hash=%s,role=%s WHERE login=%s",
                            (nw, sha(np), nr, old))
                    elif unb:
                        sql("UPDATE public.users SET login=%s,role=%s,is_blocked=FALSE,"
                            "failed_attempts=0 WHERE login=%s", (nw, nr, old))
                    else:
                        sql("UPDATE public.users SET login=%s,role=%s WHERE login=%s",
                            (nw, nr, old))
                    st.success("Сохранено")
                    st.rerun()
                except Exception as e:
                    st.error(f"Ошибка БД: {e}")


def main():
    st.set_page_config(page_title=COMPANY, layout="centered")
    if "auth" not in st.session_state:
        st.session_state.auth = False

    if not st.session_state.auth:
        page_login()
        return

    # Роль и блокировка всегда из БД
    u = get_user(st.session_state.get("login", ""))
    if not u or u["blocked"]:
        st.session_state.clear()
        st.error(MSG_LOCK if u and u["blocked"] else "Сессия сброшена")
        st.stop()
    st.session_state.role = u["role"]

    if st.session_state.role == "admin":
        page_admin()
    else:
        page_user()


if __name__ == "__main__":
    main()
