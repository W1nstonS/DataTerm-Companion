from app.apps.accounts.roles import UserRole

CREATE_PERMISSIONS: dict[UserRole, set[UserRole]] = {
    UserRole.GAME_MASTER: set(UserRole),
    UserRole.COP: {UserRole.COP, UserRole.NOBODY},
    UserRole.EBM_EMPLOYEE: {UserRole.EBM_EMPLOYEE, UserRole.NOBODY},
    UserRole.ARASAKA_EMPLOYEE: {UserRole.ARASAKA_EMPLOYEE, UserRole.NOBODY},
    UserRole.MILITECH_EMPLOYEE: {UserRole.MILITECH_EMPLOYEE, UserRole.NOBODY},
    UserRole.NOBODY: {UserRole.NOBODY},
}

READ_PERMISSIONS: dict[UserRole, set[UserRole]] = {
    UserRole.GAME_MASTER: set(UserRole),
    UserRole.COP: {UserRole.COP, UserRole.NOBODY},
    UserRole.EBM_EMPLOYEE: {UserRole.EBM_EMPLOYEE, UserRole.NOBODY},
    UserRole.ARASAKA_EMPLOYEE: {UserRole.ARASAKA_EMPLOYEE, UserRole.NOBODY},
    UserRole.MILITECH_EMPLOYEE: {UserRole.MILITECH_EMPLOYEE, UserRole.NOBODY},
    UserRole.NOBODY: {UserRole.NOBODY},
}


def can_update_or_delete(actor_role: UserRole) -> bool:
    return actor_role == UserRole.GAME_MASTER