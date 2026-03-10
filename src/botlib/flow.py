from __future__ import annotations

import inspect
from dataclasses import dataclass
from typing import Any

from .screen import Screen


PromptValue = Screen | str
PromptFactory = Any


@dataclass(slots=True)
class StepResult:
    data: dict[str, Any] | None = None
    next_step: str | None = None
    finish: bool = False


class FlowReject(Exception):
    def __init__(self, screen: PromptValue) -> None:
        super().__init__("Flow step rejected")
        self.screen = screen


@dataclass(slots=True)
class FlowStep:
    name: str
    prompt: PromptFactory = None
    handler: Any = None


class Flow:
    def __init__(self, app, name: str) -> None:
        self.app = app
        self.name = name
        self._steps: list[FlowStep] = []
        self._complete_handler = None

    def step(self, name: str, *, prompt: PromptFactory = None):
        def decorator(func):
            self._steps.append(FlowStep(name=name, prompt=prompt, handler=func))
            return func

        return decorator

    def on_complete(self, func):
        self._complete_handler = func
        return func

    async def start(
        self,
        ctx,
        *,
        initial_data: dict[str, Any] | None = None,
        reset_data: bool = True,
    ) -> None:
        if not self._steps:
            raise RuntimeError(f"Flow {self.name!r} has no steps")

        ctx.data["_flow_name"] = self.name
        ctx.data["_flow_step"] = self._steps[0].name
        ctx.data["_flow_data"] = dict(initial_data or {}) if reset_data else {**ctx.flow_data, **(initial_data or {})}
        ctx.set_state(self._state_name(self._steps[0].name))
        await self._show_prompt(ctx, self._steps[0])

    async def handle(self, ctx) -> bool:
        if ctx.data.get("_flow_name") != self.name:
            return False

        step_name = ctx.data.get("_flow_step")
        step = self._get_step(step_name)
        if step is None:
            return False

        text = (ctx.event.raw_text or "").strip()
        try:
            result = await self._invoke_handler(step.handler, ctx, text)
        except FlowReject as reject:
            await self._delete_user_message(ctx)
            await ctx.show(reject.screen)
            return True

        await self._delete_user_message(ctx)

        if isinstance(result, dict):
            flow_result = StepResult(data=result)
        elif isinstance(result, StepResult):
            flow_result = result
        else:
            flow_result = StepResult()

        if flow_result.data:
            ctx.flow_data.update(flow_result.data)

        next_step_name = flow_result.next_step or self._next_step_name(step.name)
        if flow_result.finish or next_step_name is None:
            await self._finish(ctx)
            return True

        next_step = self._get_step(next_step_name)
        if next_step is None:
            raise RuntimeError(f"Unknown step {next_step_name!r} in flow {self.name!r}")

        ctx.data["_flow_step"] = next_step.name
        ctx.set_state(self._state_name(next_step.name))
        await self._show_prompt(ctx, next_step)
        return True

    @staticmethod
    def next(*, step: str, data: dict[str, Any] | None = None) -> StepResult:
        return StepResult(data=data, next_step=step)

    @staticmethod
    def finish(data: dict[str, Any] | None = None) -> StepResult:
        return StepResult(data=data, finish=True)

    @staticmethod
    def reject(screen: PromptValue) -> None:
        raise FlowReject(screen)

    def _state_name(self, step_name: str) -> str:
        return f"__flow__:{self.name}:{step_name}"

    def _get_step(self, name: str | None) -> FlowStep | None:
        if name is None:
            return None
        for step in self._steps:
            if step.name == name:
                return step
        return None

    def _next_step_name(self, current_name: str) -> str | None:
        for index, step in enumerate(self._steps):
            if step.name == current_name:
                if index + 1 < len(self._steps):
                    return self._steps[index + 1].name
                return None
        return None

    async def _show_prompt(self, ctx, step: FlowStep) -> None:
        if step.prompt is None:
            return
        if callable(step.prompt):
            prompt = await self._invoke_handler(step.prompt, ctx, ctx.flow_data)
        else:
            prompt = step.prompt
        await ctx.show(prompt)

    async def _finish(self, ctx) -> None:
        result_data = dict(ctx.flow_data)
        ctx.set_state(None)
        ctx.data.pop("_flow_name", None)
        ctx.data.pop("_flow_step", None)
        ctx.data.pop("_flow_data", None)
        if self._complete_handler is not None:
            await self._invoke_handler(self._complete_handler, ctx, result_data)

    @staticmethod
    async def _invoke_handler(handler, ctx, payload):
        if handler is None:
            return None
        params = inspect.signature(handler).parameters
        if len(params) >= 2:
            result = handler(ctx, payload)
        else:
            result = handler(ctx)
        if inspect.isawaitable(result):
            return await result
        return result

    @staticmethod
    async def _delete_user_message(ctx) -> None:
        if hasattr(ctx.event, "delete"):
            try:
                await ctx.event.delete()
            except Exception:
                return
