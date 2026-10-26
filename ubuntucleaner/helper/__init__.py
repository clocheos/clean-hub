"""The root helper: a small D-Bus service that does the cleaning that needs
admin rights, after asking polkit whether the caller is allowed to.
"""

BUS_NAME = 'com.ubuntu_cleaner.daemon'
OBJECT_PATH = '/com/ubuntu_cleaner/daemon'
INTERFACE = 'com.ubuntu_cleaner.daemon'
POLKIT_ACTION = 'com.ubuntu-cleaner.daemon.clean'

ERROR_ACCESS_DENIED = 'com.ubuntu_cleaner.daemon.AccessDenied'
ERROR_INVALID_ARGS = 'com.ubuntu_cleaner.daemon.InvalidArgs'
ERROR_FAILED = 'com.ubuntu_cleaner.daemon.Failed'

# Per-item methods answer a(sbs): (item, ok, message).
# Package methods answer (bs): (ok, apt/dpkg output).
INTROSPECTION_XML = '''
<node>
  <interface name="%s">
    <method name="GetVersion">
      <arg type="s" name="version" direction="out"/>
    </method>
    <method name="DeleteAptCacheFiles">
      <arg type="as" name="file_names" direction="in"/>
      <arg type="a(sbs)" name="results" direction="out"/>
    </method>
    <method name="RemovePackages">
      <arg type="as" name="packages" direction="in"/>
      <arg type="b" name="ok" direction="out"/>
      <arg type="s" name="output" direction="out"/>
    </method>
    <method name="PurgeConfigs">
      <arg type="as" name="packages" direction="in"/>
      <arg type="b" name="ok" direction="out"/>
      <arg type="s" name="output" direction="out"/>
    </method>
    <method name="RemoveSnapRevisions">
      <arg type="a(ss)" name="revisions" direction="in"/>
      <arg type="a(sbs)" name="results" direction="out"/>
    </method>
    <method name="DeleteCrashReports">
      <arg type="as" name="file_names" direction="in"/>
      <arg type="a(sbs)" name="results" direction="out"/>
    </method>
    <method name="DeleteJournalFiles">
      <arg type="as" name="paths" direction="in"/>
      <arg type="a(sbs)" name="results" direction="out"/>
    </method>
  </interface>
</node>
''' % INTERFACE

