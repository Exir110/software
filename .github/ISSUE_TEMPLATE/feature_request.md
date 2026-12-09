name: Feature request
description: 提出一个新功能或改进
title: "[Feature] "
labels: ["type:feature"]
body:
  - type: textarea
    id: story
    attributes:
      label: 用户故事
      placeholder: "作为 <角色>，我希望 <能力>，以便 <价值>。"
    validations:
      required: true
  - type: textarea
    id: acceptance
    attributes:
      label: 验收标准
      placeholder: "- Given ... When ... Then ..."
    validations:
      required: true
  - type: dropdown
    id: priority
    attributes:
      label: 优先级
      options: ["P0 必须", "P1 应该", "P2 可以"]
    validations:
      required: true
