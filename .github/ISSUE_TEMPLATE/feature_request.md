name: Feature request
description: 提建议 / Suggest an idea
labels: [enhancement]
body:
  - type: textarea
    id: idea
    attributes:
      label: 想要什么功能 / What would you like?
      placeholder: 例如：扳机曲线预设、更多映射、光条联动、macOS/Linux 支持……
    validations:
      required: true
  - type: textarea
    id: why
    attributes:
      label: 为什么需要 / Why is it useful?
    validations:
      required: true
