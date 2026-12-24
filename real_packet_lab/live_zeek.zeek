# Live Zeek 9.0.2 config for Real-Packet IoT Lab
# Flush conn.log quickly so real CLI attacks show up in Guardian SOC within ~1-2 seconds.
redef tcp_attempt_delay = 1secs;
redef tcp_inactivity_timeout = 3secs;
redef udp_inactivity_timeout = 2secs;
redef Log::default_rotation_interval = 0secs;

event flush_conn_log()
{
    Log::flush(Conn::LOG);
    schedule 1secs { flush_conn_log() };
}

event zeek_init()
{
    schedule 1secs { flush_conn_log() };
}
