package com.aicv.workflow.dto.events;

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
public class CvParseRequestedEvent extends BaseEvent {

    private String cvId;
    private String fileUrl;
    private String fileType;
    private String targetCareerId;
}
