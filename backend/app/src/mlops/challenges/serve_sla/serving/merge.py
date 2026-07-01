"""Blend of the classifier and regressor branches — per-row, no batch ranking."""
import numpy as np


def merge_fun(Y_HAT_REG, Y_HAT_CLS, a=2.96, b=1, c=0.52):
    y_fun = (Y_HAT_REG > 0) * c * np.abs(Y_HAT_REG) ** b
    x_fun = (Y_HAT_CLS > 0) * np.abs(Y_HAT_CLS) ** a
    return (1 - y_fun) * x_fun + y_fun
