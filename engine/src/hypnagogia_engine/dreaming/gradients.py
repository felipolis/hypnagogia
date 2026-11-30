"""Operations that pass gradients through steps that have none.

From Katherine Crowson's VQGAN+CLIP notebook (MIT, see `LICENSES/vqgan-clip.txt`).
Snapping latents to the codebook and clamping colors are flat almost everywhere; these
let the optimizer see through them, which is what makes dreaming with VQGAN possible.
"""

from typing import Any, cast, override

import torch
from torch.autograd import Function

# The autograd context is a bag of attributes the functions themselves define, so it is
# typed `Any` like PyTorch's own `Function.forward` signature.


class _ReplaceGrad(Function):
    """Returns `forward_value`, but sends its gradient to `backward_value`."""

    @staticmethod
    @override
    def forward(
        ctx: Any, forward_value: torch.Tensor, backward_value: torch.Tensor
    ) -> torch.Tensor:
        ctx.backward_shape = backward_value.shape
        return forward_value

    @staticmethod
    @override
    def backward(ctx: Any, grad_output: torch.Tensor) -> tuple[None, torch.Tensor]:
        return None, grad_output.sum_to_size(ctx.backward_shape)


class _ClampWithGrad(Function):
    """Clamps values, but still lets the gradient pull them back into range."""

    @staticmethod
    @override
    def forward(ctx: Any, values: torch.Tensor, low: float, high: float) -> torch.Tensor:
        ctx.low = low
        ctx.high = high
        ctx.save_for_backward(values)
        return values.clamp(low, high)

    @staticmethod
    @override
    def backward(ctx: Any, grad_output: torch.Tensor) -> tuple[torch.Tensor, None, None]:
        (values,) = ctx.saved_tensors
        overshoot = values - values.clamp(ctx.low, ctx.high)
        return grad_output * (grad_output * overshoot >= 0), None, None


def replace_grad(forward_value: torch.Tensor, backward_value: torch.Tensor) -> torch.Tensor:
    """`forward_value` going forward, with its gradient applied to `backward_value`."""
    return cast("torch.Tensor", _ReplaceGrad.apply(forward_value, backward_value))


def clamp_with_grad(values: torch.Tensor, low: float, high: float) -> torch.Tensor:
    """`values` clamped to `[low, high]`, with gradients that pull them back inside."""
    return cast("torch.Tensor", _ClampWithGrad.apply(values, low, high))


def snap_to_codebook(latents: torch.Tensor, codes: torch.Tensor) -> torch.Tensor:
    """Each latent of `(batch, height, width, dimensions)` replaced by its nearest code.

    Going forward the latents become codes; going back the gradient reaches the latents.
    """
    distances = (
        latents.pow(2).sum(dim=-1, keepdim=True) + codes.pow(2).sum(dim=1) - 2 * latents @ codes.T
    )
    one_hot = torch.nn.functional.one_hot(distances.argmin(-1), codes.shape[0])
    return replace_grad(one_hot.to(distances.dtype) @ codes, latents)
