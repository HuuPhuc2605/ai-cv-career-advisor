package com.aicv.workflow.dto.events;

import com.aicv.workflow.common.ErrorCode;
import lombok.AllArgsConstructor;
import lombok.Data;
import lombok.EqualsAndHashCode;
import lombok.NoArgsConstructor;
import lombok.experimental.SuperBuilder;

@Data
@SuperBuilder
@NoArgsConstructor
@AllArgsConstructor
@EqualsAndHashCode(callSuper = true)
public class CvParseFailedEvent extends BaseEvent {

    private String cvId;
    private boolean success;
    private ErrorCode errorCode;
}
