from enum import StrEnum


class UserRole(StrEnum):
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

    EBM_EMPLOYEE = "ebm_employee"
    ARASAKA_EMPLOYEE = "arasaka_employee"
    MILITECH_EMPLOYEE = "milititech_employee"
    NOBODY = "nobody"

    GAME_MASTER = "game_master"