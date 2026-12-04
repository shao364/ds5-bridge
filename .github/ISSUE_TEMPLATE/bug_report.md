name: Bug report
description: 报告问题 / Report a problem
labels: [bug]
body:
  - type: markdown
    attributes:
      value: |
        感谢反馈！请尽量填全，方便复现。 Thanks for reporting!
  - type: textarea
    id: what-happened
    attributes:
      label: 问题描述 / What happened?
      placeholder: 描述现象、报错、哪个功能（自适应扳机 / 触控板 / 虚拟手柄 / 串流）
    validations:
      required: true
  - type: input
    id: controller
    attributes:
      label: 手柄型号与连接方式 / Controller & connection
      placeholder: DualSense, USB / Bluetooth
    validations:
      required: true
  - type: input
    id: os
    attributes:
      label: 系统 / Windows 版本
      placeholder: Windows 11 23H2
    validations:
      required: true
  - type: textarea
    id: logs
    attributes:
      label: 自检输出 / selftest output
      description: 运行 `python ds5bridge/selftest.py` 的输出（可粘贴）
      render: shell
