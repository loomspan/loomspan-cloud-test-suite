package ai.loomspan.cloud.engine.fixture;

import ai.loomspan.api.ExecutionConfiguration;
import ai.loomspan.api.NamespaceVisibility;
import ai.loomspan.api.SkillExecutor;
import ai.loomspan.api.SkillReloader;
import ai.loomspan.api.extensions.v1.SkillExecutorInvocation;
import java.util.List;
import java.util.Map;
import org.springframework.context.SmartLifecycle;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class RegressionConfiguration {
    @Bean
    Echo regressionEcho() {
        return new Echo();
    }

    public static class Echo {
        @SkillExecutor(namespace = "suite-host", name = "echo-release")
        public String echo(SkillExecutorInvocation invocation) {
            return invocation.skillConfig().get("release") + "/" + invocation.input().get("text");
        }
    }

    @Bean
    SmartLifecycle regressionHost(SkillReloader reloader) {
        return new SmartLifecycle() {
            private volatile boolean running;

            public void start() {
                try (var candidate = reloader.prepare("suite-host", List.of(),
                        new ExecutionConfiguration("loomspan: {}"), NamespaceVisibility.PUBLIC, Map.of())) {
                    reloader.publish(candidate);
                }
                running = true;
            }

            public int getPhase() { return 0; }
            public void stop() { running = false; }
            public boolean isRunning() { return running; }
        };
    }
}
