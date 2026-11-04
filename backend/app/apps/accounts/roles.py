from enum import StrEnum


class UserRole(StrEnum):
    # Игровые роли (PC)
    ROCKERBOY = "rockerboy"
    SOLO = "solo"
    NETRUNNER = "netrunner"
    TECH = "tech"
    MEDTECH = "medtech"
    MEDIA = "media"
    COP = "cop"
    CORPORATE = "corporate"
    FIXER = "fixer"
    NOMAD = "nomad"

    # NPC-роли / фракции
    EBM_EMPLOYEE = "ebm_employee"
    ARASAKA_EMPLOYEE = "arasaka_employee"
    MILITECH_EMPLOYEE = "milititech_employee"
    NOBODY = "nobody"  # мелкая сошка, незарегистрированная компания

    # Админ
    GAME_MASTER = "game_master"