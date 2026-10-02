package com.aicv.workflow.dto;

import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.util.Map;

@Data
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class AdminWorkflowStatsResponse {

    private Map<String, Long> statusCounts;
    private long dlqAlertCount;
}
